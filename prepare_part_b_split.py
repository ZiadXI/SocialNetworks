"""Part A -> Part B handoff: leakage-free link-prediction split + SNA features.

Protocol (project rule B4: "remove test edges before computing network features")
---------------------------------------------------------------------------------
1. Universe: Largest Connected Component (LCC) of the highest-confidence (>= 900)
   undirected physical PPI graph built by ``clean_data.py``.
2. A *random* spanning tree of the LCC (Kruskal on i.i.d. random weights) is always
   kept in the feature graph so it stays connected and no protein becomes isolated.
3. The remaining (non-tree) edges are shuffled and partitioned into
       - test positives            (TEST_FRAC  of all LCC edges)
       - train supervision positives (TRAIN_FRAC of all LCC edges)
       - feature-graph edges       (everything else, ~60%)
4. Negatives (label 0) are uniformly sampled LCC protein pairs that do NOT appear in
   the raw STRING physical file at ANY score (>= 150). This avoids labelling
   low-confidence-but-real interactions as "no interaction". Train and test
   negatives are disjoint; NEG_RATIO negatives per positive.
5. Every network feature (node centralities, communities, pairwise heuristics) is
   computed ONLY on the feature graph G_feat. Neither train nor test target edges
   are present in G_feat, so train and test pairs are exchangeable: no leakage and
   no train/test distribution shift (a train positive is never "already an edge").

Outputs (data/part_b/)
----------------------
    feature_graph_edges.csv           G_feat edge list (the ONLY graph Part B may use)
    node_features_feature_graph.csv   node-level SNA features on G_feat + raw attributes
    train_pairs.csv / test_pairs.csv  u, v, label + 6 Before-SNA + 18 SNA features on G_feat
    split_manifest.json               column lists, seeds, counts and passed leakage checks
    (Optional: pass --include-hard to also export 2-hop hard-negative *_pairs_hard.csv)
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Set, Tuple

import networkx as nx
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, diags
from scipy.sparse.csgraph import shortest_path

from part_a_analysis import compute_exact_distances_and_closeness

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = DATA_DIR / "part_b"
EDGES_PATH = DATA_DIR / "clean_human_ppi.csv"
META_PATH = DATA_DIR / "clean_protein_metadata.csv"
RAW_LINKS_PATH = DATA_DIR / "9606.protein.physical.links.v12.5.txt"
RAW_INFO_PATH = DATA_DIR / "9606.protein.info.v12.0.txt"

SEED = 42
TEST_FRAC = 0.20
TRAIN_FRAC = 0.20
NEG_RATIO = 1  # negatives per positive (1 => balanced)
BETWEENNESS_K = 500

BIO_KEYWORD_STEMS: Tuple[str, ...] = (
    "mitochondri", "ribosom", "proteasom", "spliceosom", "chromatin", "histone",
    "nucleosom", "kinase", "phosphatase", "ubiquitin", "golgi", "endoplasmic",
    "vesicl", "endosom", "lysosom", "peroxisom", "membrane", "receptor",
    "transcrip", "polymerase", "chaperon", "microtubul", "actin", "centrosom",
    "cilium", "synap", "channel", "transporter",
)

BEFORE_SNA_FEATURES: List[str] = [
    "protein_size_u",
    "protein_size_v",
    "size_diff",
    "size_ratio",
    "annot_tfidf_cosine",
    "shared_keywords",
]

SNA_ONLY_FEATURES: List[str] = [
    "common_neighbors",
    "jaccard",
    "adamic_adar",
    "resource_allocation",
    "preferential_attachment",
    "l3_score",
    "shortest_path_dist",
    "same_community",
    "degree_sum",
    "degree_diff",
    "betweenness_sum",
    "betweenness_diff",
    "closeness_sum",
    "closeness_diff",
    "pagerank_sum",
    "pagerank_diff",
    "clustering_sum",
    "clustering_diff",
]

AFTER_SNA_FEATURES: List[str] = BEFORE_SNA_FEATURES + SNA_ONLY_FEATURES

Pair = Tuple[str, str]


def canon(u: str, v: str) -> Pair:
    return (u, v) if u < v else (v, u)


def load_lcc() -> Tuple[nx.Graph, Dict[Pair, int]]:
    edges = pd.read_csv(EDGES_PATH)
    G = nx.Graph()
    G.add_weighted_edges_from(edges[["source", "target", "confidence_score"]].itertuples(index=False, name=None))
    lcc = max(nx.connected_components(G), key=len)
    G_lcc = G.subgraph(lcc).copy()
    scores = {canon(u, v): int(d["weight"]) for u, v, d in G_lcc.edges(data=True)}
    logger.info("LCC: %d nodes, %d edges (full >=900 graph: %d / %d)",
                G_lcc.number_of_nodes(), G_lcc.number_of_edges(), G.number_of_nodes(), G.number_of_edges())
    return G_lcc, scores


def load_all_scored_pairs() -> Set[Pair]:
    """Every protein pair in the raw STRING physical file (any score >= 150), as gene symbols."""
    info = pd.read_csv(RAW_INFO_PATH, sep="\t", usecols=["#string_protein_id", "preferred_name"])
    id2name = dict(zip(info["#string_protein_id"], info["preferred_name"]))
    raw = pd.read_csv(RAW_LINKS_PATH, sep=" ", usecols=["protein1", "protein2"])
    a = raw["protein1"].map(id2name).to_numpy()
    b = raw["protein2"].map(id2name).to_numpy()
    pairs = {canon(x, y) for x, y in zip(a, b) if isinstance(x, str) and isinstance(y, str) and x != y}
    logger.info("Raw STRING physical pairs (any score): %d", len(pairs))
    return pairs


def split_edges(G: nx.Graph, rng: np.random.Generator) -> Tuple[List[Pair], List[Pair], List[Pair], int]:
    for u, v in G.edges():
        G[u][v]["rand_w"] = rng.random()
    tree = {canon(u, v) for u, v in nx.minimum_spanning_edges(G, weight="rand_w", data=False)}
    non_tree = sorted(canon(u, v) for u, v in G.edges() if canon(u, v) not in tree)
    rng.shuffle(non_tree)
    E = G.number_of_edges()
    n_test, n_train = int(round(TEST_FRAC * E)), int(round(TRAIN_FRAC * E))
    if n_test + n_train > len(non_tree):
        raise ValueError("Not enough non-tree edges for the requested split fractions.")
    test_pos = non_tree[:n_test]
    train_pos = non_tree[n_test:n_test + n_train]
    feat_edges = sorted(tree) + non_tree[n_test + n_train:]
    return feat_edges, train_pos, test_pos, len(tree)


def sample_negatives(nodes: List[str], n: int, forbidden: Set[Pair], rng: np.random.Generator) -> List[Pair]:
    out: Set[Pair] = set()
    arr = np.array(nodes)
    while len(out) < n:
        a = arr[rng.integers(0, len(arr), size=2 * n)]
        b = arr[rng.integers(0, len(arr), size=2 * n)]
        for x, y in zip(a, b):
            if x == y:
                continue
            p = canon(x, y)
            if p in forbidden or p in out:
                continue
            out.add(p)
            if len(out) == n:
                break
    return sorted(out)


def sample_hard_negatives(G: nx.Graph, n: int, forbidden: Set[Pair], rng: np.random.Generator) -> List[Pair]:
    """Distance-2 negatives: pairs sharing >= 1 neighbour in G_feat but absent from STRING.

    Uniform negatives are almost always far apart (mean distance ~5.8 hops), which makes
    neighbourhood heuristics trivially separating. These 'hard' negatives control for that.
    """
    nodes = list(G.nodes())
    nbrs = {u: list(G.neighbors(u)) for u in nodes}
    out: Set[Pair] = set()
    while len(out) < n:
        a = nodes[rng.integers(len(nodes))]
        b = nbrs[a][rng.integers(len(nbrs[a]))]
        c = nbrs[b][rng.integers(len(nbrs[b]))]
        if c == a or G.has_edge(a, c):
            continue
        p = canon(a, c)
        if p in forbidden or p in out:
            continue
        out.add(p)
    return sorted(out)


def node_features(G: nx.Graph, meta: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int], float]:
    nodes = list(G.nodes())
    t0 = time.time()
    _, _, closeness, harmonic, _ = compute_exact_distances_and_closeness(G, nodes, set(nodes))
    betweenness = nx.betweenness_centrality(G, k=BETWEENNESS_K, normalized=True, seed=SEED)
    pagerank = nx.pagerank(G, weight=None)
    eigen = nx.eigenvector_centrality_numpy(G, weight=None)
    clustering = nx.clustering(G)
    core = nx.core_number(G)
    comms = sorted(nx.community.louvain_communities(G, weight=None, seed=SEED), key=len, reverse=True)
    q = nx.community.modularity(G, comms, weight=None)
    comm_map = {n: cid for cid, c in enumerate(comms) for n in c}
    logger.info("G_feat node features in %.1fs | Louvain: %d communities, Q=%.4f", time.time() - t0, len(comms), q)
    df = pd.DataFrame({
        "gene_name": nodes,
        "degree": [G.degree(n) for n in nodes],
        "strength": [sum(d["weight"] for _, _, d in G.edges(n, data=True)) / 1000.0 for n in nodes],
        "betweenness": [betweenness[n] for n in nodes],
        "closeness": [closeness[n] for n in nodes],
        "harmonic_closeness": [harmonic[n] for n in nodes],
        "pagerank": [pagerank[n] for n in nodes],
        "eigenvector": [float(eigen[n]) for n in nodes],
        "clustering_coeff": [clustering[n] for n in nodes],
        "core_number": [core[n] for n in nodes],
        "community_id": [comm_map[n] for n in nodes],
    })
    df = df.merge(meta[["gene_name", "protein_size", "description"]], on="gene_name", how="left")
    return df, comm_map, q


def pair_features(G: nx.Graph, pairs: List[Pair], comm_map: Dict[str, int]) -> pd.DataFrame:
    """Pairwise heuristics on G_feat via sparse linear algebra (A = unweighted adjacency)."""
    nodes = list(G.nodes())
    idx = {n: i for i, n in enumerate(nodes)}
    A: csr_matrix = nx.to_scipy_sparse_array(G, nodelist=nodes, weight=None, format="csr").astype(np.float64)
    k = np.asarray(A.sum(axis=1)).ravel()
    us = np.array([idx[u] for u, _ in pairs])
    vs = np.array([idx[v] for _, v in pairs])

    shared = A[us].multiply(A[vs]).tocsr()  # row i: indicator of common neighbours of pair i
    cn = np.asarray(shared.sum(axis=1)).ravel()
    inv_log = np.where(k > 1, 1.0 / np.log(np.maximum(k, 2)), 0.0)
    aa = shared @ inv_log
    ra = shared @ np.where(k > 0, 1.0 / np.maximum(k, 1), 0.0)
    union = k[us] + k[vs] - cn
    jac = np.divide(cn, union, out=np.zeros_like(cn), where=union > 0)
    pa = k[us] * k[vs]

    # L3 (Kovacs et al., 2019): sum over paths u-a-b-v of 1/sqrt(k_a k_b) = (A D^-1/2 A D^-1/2 A)_uv
    d_inv_sqrt = diags(1.0 / np.sqrt(np.maximum(k, 1)))
    M = (A @ d_inv_sqrt @ A @ d_inv_sqrt).tocsr()
    l3 = np.asarray(M[us].multiply(A[vs]).sum(axis=1)).ravel()

    # Shortest-path distance in G_feat (target edge is never present in G_feat)
    dist = np.full(len(pairs), np.inf)
    order = np.argsort(us)
    uniq = np.unique(us)
    for s in range(0, len(uniq), 500):
        chunk = uniq[s:s + 500]
        D = shortest_path(A, directed=False, unweighted=True, indices=chunk)
        row_of = {g: r for r, g in enumerate(chunk)}
        sel = order[np.isin(us[order], chunk)]
        dist[sel] = D[[row_of[g] for g in us[sel]], vs[sel]]

    return pd.DataFrame({
        "common_neighbors": cn.astype(int),
        "jaccard": jac,
        "adamic_adar": aa,
        "resource_allocation": ra,
        "preferential_attachment": pa.astype(np.int64),
        "l3_score": l3,
        "shortest_path_dist": dist,
        "same_community": [int(comm_map[u] == comm_map[v]) for u, v in pairs],
    })


def prepare_node_lookup_tables(nf: pd.DataFrame) -> Tuple[Dict[str, int], csr_matrix, np.ndarray]:
    """Fit L2-normalised TF-IDF on non-network protein annotations and build binary
    biological keyword indicators for all proteins in G_feat."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    node_to_row = {name: idx for idx, name in enumerate(nf["gene_name"].tolist())}
    descriptions = nf["description"].fillna("").astype(str).tolist()
    tfidf = TfidfVectorizer(
        stop_words="english",
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]{2,}\b",
        sublinear_tf=True,
        norm="l2",
    )
    tfidf_mat: csr_matrix = tfidf.fit_transform(descriptions).tocsr()

    lower_descs = [d.lower() for d in descriptions]
    kw_mat = np.zeros((len(descriptions), len(BIO_KEYWORD_STEMS)), dtype=np.int16)
    for j, stem in enumerate(BIO_KEYWORD_STEMS):
        kw_mat[:, j] = [1 if stem in text else 0 for text in lower_descs]
    return node_to_row, tfidf_mat, kw_mat


def attribute_and_centrality_pair_features(
    nf: pd.DataFrame,
    pairs: List[Pair],
    node_to_row: Dict[str, int],
    tfidf_mat: csr_matrix,
    kw_mat: np.ndarray,
) -> pd.DataFrame:
    """Compute Before-SNA non-network pair attributes (sizes, TF-IDF cosine, shared
    biological keywords) plus G_feat node-centrality pair aggregations (sum & |diff|)."""
    u_idx = np.array([node_to_row[u] for u, _ in pairs], dtype=np.int64)
    v_idx = np.array([node_to_row[v] for _, v in pairs], dtype=np.int64)

    sizes = nf["protein_size"].fillna(0).to_numpy(dtype=np.float64)
    su = sizes[u_idx]
    sv = sizes[v_idx]
    s_diff = np.abs(su - sv)
    s_max = np.maximum(np.maximum(su, sv), 1.0)
    s_min = np.minimum(su, sv)
    s_ratio = np.where((su > 0) & (sv > 0), s_min / s_max, 0.0)

    # Exact cosine similarity since rows of tfidf_mat are L2-normalised
    tfidf_cos = np.asarray(tfidf_mat[u_idx].multiply(tfidf_mat[v_idx]).sum(axis=1)).ravel()
    shared_kw = np.sum(kw_mat[u_idx] * kw_mat[v_idx], axis=1).astype(int)

    out: Dict[str, np.ndarray] = {
        "protein_size_u": su.astype(int),
        "protein_size_v": sv.astype(int),
        "size_diff": s_diff.astype(int),
        "size_ratio": np.round(s_ratio, 6),
        "annot_tfidf_cosine": np.round(tfidf_cos, 6),
        "shared_keywords": shared_kw,
    }

    for col, prefix in (
        ("degree", "degree"),
        ("betweenness", "betweenness"),
        ("closeness", "closeness"),
        ("pagerank", "pagerank"),
        ("clustering_coeff", "clustering"),
    ):
        arr = nf[col].to_numpy(dtype=np.float64)
        au, av = arr[u_idx], arr[v_idx]
        if col == "degree":
            out[f"{prefix}_sum"] = (au + av).astype(int)
            out[f"{prefix}_diff"] = np.abs(au - av).astype(int)
        else:
            out[f"{prefix}_sum"] = np.round(au + av, 6)
            out[f"{prefix}_diff"] = np.round(np.abs(au - av), 6)

    return pd.DataFrame(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build zero-leakage Part B link-prediction split.")
    parser.add_argument(
        "--include-hard",
        action="store_true",
        help="Also write 2-hop hard-negative CSVs (train_pairs_hard.csv, test_pairs_hard.csv).",
    )
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    t_start = time.time()

    G, scores = load_lcc()
    all_scored = load_all_scored_pairs()
    meta = pd.read_csv(META_PATH)

    feat_edges, train_pos, test_pos, n_tree = split_edges(G, rng)
    nodes = sorted(G.nodes())
    forbidden = set(all_scored) | set(scores)
    train_neg = sample_negatives(nodes, NEG_RATIO * len(train_pos), forbidden, rng)
    test_neg = sample_negatives(nodes, NEG_RATIO * len(test_pos), forbidden | set(train_neg), rng)

    G_feat = nx.Graph()
    G_feat.add_nodes_from(G.nodes())
    G_feat.add_weighted_edges_from((u, v, scores[(u, v)]) for u, v in feat_edges)

    # ---- Leakage / integrity assertions -------------------------------------------------
    s_feat, s_tr, s_te = set(feat_edges), set(train_pos), set(test_pos)
    s_trn, s_ten = set(train_neg), set(test_neg)
    checks = {
        "feature_graph_disjoint_from_train_targets": not (s_feat & s_tr),
        "feature_graph_disjoint_from_test_targets": not (s_feat & s_te),
        "train_test_positive_disjoint": not (s_tr & s_te),
        "train_test_negative_disjoint": not (s_trn & s_ten),
        "negatives_absent_from_raw_string_any_score": not ((s_trn | s_ten) & forbidden),
        "partition_covers_all_lcc_edges": len(s_feat) + len(s_tr) + len(s_te) == G.number_of_edges(),
        "feature_graph_connected": nx.is_connected(G_feat),
        "feature_graph_no_isolated_nodes": min(dict(G_feat.degree()).values()) >= 1,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise AssertionError(f"Leakage/integrity checks failed: {failed}")
    logger.info("All %d leakage/integrity checks passed", len(checks))

    # ---- Features on G_feat only ---------------------------------------------------------
    nf, comm_map, q_feat = node_features(G_feat, meta)
    assert int(nf["degree"].sum()) == 2 * G_feat.number_of_edges()
    node_to_row, tfidf_mat, kw_mat = prepare_node_lookup_tables(nf)

    def build(pos: List[Pair], neg: List[Pair], split: str) -> pd.DataFrame:
        pairs = pos + neg
        df = pd.DataFrame(pairs, columns=["u", "v"])
        df["label"] = [1] * len(pos) + [0] * len(neg)
        df["split"] = split
        attr_cent_df = attribute_and_centrality_pair_features(nf, pairs, node_to_row, tfidf_mat, kw_mat)
        topo_df = pair_features(G_feat, pairs, comm_map)
        df = pd.concat([df, attr_cent_df[BEFORE_SNA_FEATURES], topo_df, attr_cent_df[SNA_ONLY_FEATURES[8:]]], axis=1)
        return df.sample(frac=1.0, random_state=SEED).reset_index(drop=True)

    train_df = build(train_pos, train_neg, "train")
    test_df = build(test_pos, test_neg, "test")

    # Optional robustness scenario: same positives, distance-2 ("hard") negatives
    used = forbidden | s_trn | s_ten
    train_neg_hard = sample_hard_negatives(G_feat, len(train_pos), used, rng)
    test_neg_hard = sample_hard_negatives(G_feat, len(test_pos), used | set(train_neg_hard), rng)
    assert not (set(train_neg_hard) & set(test_neg_hard))
    assert not ((set(train_neg_hard) | set(test_neg_hard)) & forbidden)
    train_hard_df = build(train_pos, train_neg_hard, "train_hard")
    test_hard_df = build(test_pos, test_neg_hard, "test_hard")

    checks["all_feature_matrices_finite_no_nan"] = bool(
        all(
            not d[AFTER_SNA_FEATURES].isna().any().any()
            and np.isfinite(d[AFTER_SNA_FEATURES].to_numpy(dtype=np.float64)).all()
            for d in (train_df, test_df, train_hard_df, test_hard_df)
        )
    )
    if not checks["all_feature_matrices_finite_no_nan"]:
        raise AssertionError("Found NaN or Inf in exported Part B feature matrices.")

    if args.include_hard:
        train_hard_df.to_csv(OUT_DIR / "train_pairs_hard.csv", index=False)
        test_hard_df.to_csv(OUT_DIR / "test_pairs_hard.csv", index=False)

    pd.DataFrame([(u, v, scores[(u, v)]) for u, v in feat_edges], columns=["source", "target", "confidence_score"]) \
        .to_csv(OUT_DIR / "feature_graph_edges.csv", index=False)
    nf.to_csv(OUT_DIR / "node_features_feature_graph.csv", index=False)
    train_df.to_csv(OUT_DIR / "train_pairs.csv", index=False)
    test_df.to_csv(OUT_DIR / "test_pairs.csv", index=False)

    manifest = {
        "seed": SEED, "score_threshold": 900, "universe": "LCC of >=900 graph",
        "lcc_nodes": G.number_of_nodes(), "lcc_edges": G.number_of_edges(),
        "spanning_tree_edges_forced_into_feature_graph": n_tree,
        "feature_graph_edges": len(feat_edges), "train_pos": len(train_pos), "train_neg": len(train_neg),
        "test_pos": len(test_pos), "test_neg": len(test_neg), "neg_ratio": NEG_RATIO,
        "negative_sampling": "uniform random LCC pairs absent from raw STRING physical file at any score",
        "feature_graph_louvain_communities": int(nf["community_id"].nunique()),
        "feature_graph_modularity_q": q_feat, "betweenness_k": BETWEENNESS_K,
        "before_sna_features": BEFORE_SNA_FEATURES,
        "sna_only_features": SNA_ONLY_FEATURES,
        "after_sna_features": AFTER_SNA_FEATURES,
        "checks": checks,
        "pair_feature_means_by_label": {
            s: d.groupby("label")[[
                "annot_tfidf_cosine", "shared_keywords", "size_ratio",
                "common_neighbors", "jaccard", "adamic_adar", "preferential_attachment",
                "l3_score", "shortest_path_dist", "same_community",
                "degree_sum", "pagerank_sum", "clustering_sum",
            ]].mean().round(4).to_dict()
            for s, d in (("train", train_df), ("test", test_df), ("train_hard", train_hard_df), ("test_hard", test_hard_df))
        },
        "hard_negative_sampling": "2-hop random walk in G_feat (shortest-path distance exactly 2), absent from raw STRING",
    }
    (OUT_DIR / "split_manifest.json").write_text(json.dumps(manifest, indent=2, default=float), encoding="utf-8")
    logger.info("Wrote Part B split to %s in %.1fs", OUT_DIR, time.time() - t_start)
    logger.info("feature graph=%d | train=%d (+%d/-%d) | test=%d (+%d/-%d)", len(feat_edges), len(train_df),
                len(train_pos), len(train_neg), len(test_df), len(test_pos), len(test_neg))


if __name__ == "__main__":
    main()
