"""Verification suite for Part A SNA deliverables and Part B zero-leakage split.
Runnable via either `python -m unittest discover -s tests -v` or `pytest`.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent


class TestPartAAndPartBSplit(unittest.TestCase):
    def test_part_a_artifacts_and_handshaking(self) -> None:
        edges = pd.read_csv(BASE_DIR / "data" / "clean_human_ppi.csv")
        nodes = pd.read_csv(BASE_DIR / "output" / "part_a_node_metrics.csv")
        metrics = json.loads((BASE_DIR / "output" / "part_a_metrics.json").read_text(encoding="utf-8"))

        # Simple undirected graph invariants
        self.assertEqual(len(edges), 70_797)
        self.assertEqual(len(nodes), 11_442)
        self.assertTrue((edges["source"] != edges["target"]).all(), "Self-loops detected!")
        self.assertTrue((edges["confidence_score"] >= 900).all(), "Below-threshold edges detected!")
        canonical = pd.DataFrame({
            "u": edges[["source", "target"]].min(axis=1),
            "v": edges[["source", "target"]].max(axis=1),
        })
        self.assertFalse(canonical.duplicated().any(), "Duplicate undirected edges detected!")

        # Handshaking lemma & metric bounds
        self.assertEqual(int(nodes["degree"].sum()), 2 * len(edges))
        self.assertEqual(int(nodes["degree"].sum()), metrics["sum_degrees"])
        self.assertTrue(((nodes["clustering_coeff"] >= 0.0) & (nodes["clustering_coeff"] <= 1.0)).all())
        self.assertTrue(0.80 < metrics["modularity_q"] < 0.85)
        self.assertEqual(metrics["diameter_giant"], 16)
        self.assertGreater(metrics["sw_sigma"], 200.0)

        # Required figures, GraphML, docs & PDF report exist and are non-empty
        for rel in (
            "README.md",
            "PART_B_GUIDE.md",
            "Project_Report_PartA_Human_PPI_Network.pdf",
            "figures/fig1_degree_distribution.png",
            "figures/fig2_top_centralities.png",
            "figures/fig3_community_sizes.png",
            "figures/fig4_adjacency_heatmap.png",
            "figures/fig5_cytoscape_communities.png",
            "figures/fig6_paths_and_clustering.png",
            "output/top300_core_ppi.graphml",
        ):
            p = BASE_DIR / rel
            self.assertTrue(p.exists() and p.stat().st_size > 1_000, f"Missing or empty output: {rel}")

        # Ensure pruned/confusing files remain absent
        for obsolete in (
            "PROJECT_PART_A_ROADMAP.md",
            "build_part_a_report_pdf.py",
            "output/node_features_for_ml.csv",
            "output/full_human_ppi.graphml",
            "output/top300_core_ppi_cytoscape.csv",
            "output/top10_hubs_adjacency_matrix.csv",
            "figures/fig5_cytoscape_communities_cropped.png",
        ):
            self.assertFalse((BASE_DIR / obsolete).exists(), f"Obsolete file still present: {obsolete}")

    def test_part_b_split_zero_leakage_and_completeness(self) -> None:
        part_b = BASE_DIR / "data" / "part_b"
        manifest = json.loads((part_b / "split_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(all(manifest["checks"].values()), f"Manifest check failed: {manifest['checks']}")

        feat_edges = pd.read_csv(part_b / "feature_graph_edges.csv")
        nf = pd.read_csv(part_b / "node_features_feature_graph.csv")
        train_df = pd.read_csv(part_b / "train_pairs.csv")
        test_df = pd.read_csv(part_b / "test_pairs.csv")

        self.assertEqual(len(feat_edges), 41_748)
        self.assertEqual(len(nf), 10_196)
        self.assertEqual(int(nf["degree"].sum()), 2 * len(feat_edges))
        self.assertGreaterEqual(int(nf["degree"].min()), 1, "Isolated node in G_feat!")

        def pair_set(df: pd.DataFrame, u_col: str = "u", v_col: str = "v") -> set[tuple[str, str]]:
            a = df[u_col].to_numpy()
            b = df[v_col].to_numpy()
            return {(x, y) if x < y else (y, x) for x, y in zip(a, b)}

        s_feat = pair_set(feat_edges, "source", "target")
        s_tr_pos = pair_set(train_df[train_df["label"] == 1])
        s_te_pos = pair_set(test_df[test_df["label"] == 1])
        s_tr_neg = pair_set(train_df[train_df["label"] == 0])
        s_te_neg = pair_set(test_df[test_df["label"] == 0])

        # Rule B4 strict disjointness
        self.assertFalse(s_feat & s_tr_pos, "Train target edges leaked into G_feat!")
        self.assertFalse(s_feat & s_te_pos, "Test target edges leaked into G_feat!")
        self.assertFalse(s_tr_pos & s_te_pos, "Train and test positives overlap!")
        self.assertFalse(s_tr_neg & s_te_neg, "Train and test negatives overlap!")
        self.assertEqual(len(s_feat) + len(s_tr_pos) + len(s_te_pos), 69_580)

        # Schema & finiteness checks
        after_cols = manifest["after_sna_features"]
        before_cols = manifest["before_sna_features"]
        self.assertEqual(len(before_cols), 6)
        self.assertEqual(len(after_cols), 24)

        for d in (train_df, test_df):
            self.assertEqual(len(d), 27_832)
            self.assertEqual(set(d["label"].value_counts().to_dict().values()), {13_916})
            self.assertTrue(set(after_cols).issubset(d.columns))
            arr = d[after_cols].to_numpy(dtype=np.float64)
            self.assertTrue(np.isfinite(arr).all(), "NaN or Inf found in feature matrix!")
            self.assertTrue((d["shortest_path_dist"] >= 2.0).all(), "Direct 1-hop edge leaked into pairs!")


if __name__ == "__main__":
    unittest.main(verbosity=2)
