# Part B Onboarding & Execution Guide (Machine Learning: Before vs. After SNA)

Welcome to **Part B** of our Social Networks Final Project!  
If you have **zero prior context** on what Part A built, read this 5-minute guide from top to bottom—everything is already cleaned, split without data leakage, and ready for you to train models immediately.

---

## 1. The Project in 60 Seconds

* **What is our dataset?**  
  The **Human Physical Protein–Protein Interaction (PPI) Network** from **STRING v12.5** (*Homo sapiens*, taxonomy ID `9606`, highest-confidence score $\ge 900$).
  * **Nodes (`11,442` proteins):** Real human proteins mapped to gene symbols (e.g., tumor suppressor `TP53`, cancer receptor `EGFR`, Alzheimer's Tau `MAPT`, ribosomal subunits `RPS27A`). Each protein has non-network biological metadata: amino-acid length (`protein_size`) and a text `description` of its cellular function.
  * **Edges (`70,797` physical links):** Experimentally supported physical binding between two proteins inside human cells.
* **What did Part A already finish?**  
  Part A cleaned the raw STRING database into a simple undirected graph, computed all topological measurements (degree distribution $\gamma = 2.04$, exact Giant Component diameter = `16` hops, average path length = `4.98` hops, clustering $C = 0.4692$ = `351x` random, Degree/Betweenness/Closeness/PageRank centralities, and Louvain communities with modularity $Q = 0.8146$), generated all Cytoscape & statistical figures (`figures/fig1`–`fig6`), and compiled [Project_Report_PartA_Human_PPI_Network.pdf](Project_Report_PartA_Human_PPI_Network.pdf).
* **What is YOUR goal in Part B?**  
  Solve **Binary Link Prediction**—predicting whether a pair of proteins $(u, v)$ physically interacts (`label = 1`) or does not interact (`label = 0`)—under **two feature sets**:
  1. **Before SNA:** Non-network biological protein attributes *only* (`6` features).
  2. **After SNA:** Those exact same `6` biological attributes **plus** `18` network features derived from Social Network Analysis (`24` features total).  
  Then quantify how much SNA boosts accuracy/F1/ROC-AUC and explain *which* network properties drive human protein interactions (**B1 through B6**).

---

## 2. Which Files Do You Touch? (Only `data/part_b/`!)

Everything you need for Part B lives inside **`data/part_b/`**:

| File | Rows × Cols | What It Is | Do You Load It? |
| :--- | :--- | :--- | :--- |
| **`data/part_b/train_pairs.csv`** | `27,832 × 28` | Balanced training pairs (`13,916` positive links + `13,916` negative non-links) with all **Before-SNA** and **After-SNA** features pre-computed. | **YES (Train here)** |
| **`data/part_b/test_pairs.csv`** | `27,832 × 28` | Balanced held-out test pairs (`13,916` positive + `13,916` negative) scored strictly without data leakage. | **YES (Evaluate here)** |
| **`data/part_b/split_manifest.json`** | JSON | Stores the exact `before_sna_features` (`6` cols) and `after_sna_features` (`24` cols) lists, random seed (`42`), and leakage verification checks. | **YES (Read column lists)** |
| `data/part_b/feature_graph_edges.csv` | `41,748` edges | The connected 60% training subgraph ($G_{\text{feat}}$) on which all SNA features were computed (kept for reference or custom graph features). | Optional |
| `data/part_b/node_features_feature_graph.csv` | `10,196 × 13` | Per-protein centralities & communities on $G_{\text{feat}}$ (already aggregated into `train_pairs.csv` / `test_pairs.csv`). | Optional |

> **IMPORTANT — Data Leakage Rule (Rubric B4):**  
> Do **NOT** join `output/part_a_node_metrics.csv` or `data/clean_human_ppi.csv` onto your training/test pairs! Those files contain **100% of the network edges** (for Part A's descriptive topology report). Using them in Part B would leak the held-out test edges into your features. Stick strictly to `data/part_b/train_pairs.csv` and `data/part_b/test_pairs.csv`—leakage prevention is already 100% handled for you there!

---

## 3. Copy-Paste Quickstart (Load Everything in 15 Lines)

Run `pip install -r requirements.txt` first, then start your Part B script or notebook with:

```python
import json
import pandas as pd

# 1. Load pre-split zero-leakage datasets and official feature lists
train_df = pd.read_csv("data/part_b/train_pairs.csv")
test_df  = pd.read_csv("data/part_b/test_pairs.csv")
manifest = json.loads(open("data/part_b/split_manifest.json", encoding="utf-8").read())

BEFORE_COLS = manifest["before_sna_features"]  # 6 non-network biological features
AFTER_COLS  = manifest["after_sna_features"]   # 24 features (6 biological + 18 SNA)

# 2. Extract exact same split for Before SNA vs. After SNA (Rubric B4)
X_train_before, X_test_before = train_df[BEFORE_COLS], test_df[BEFORE_COLS]
X_train_after,  X_test_after  = train_df[AFTER_COLS],  test_df[AFTER_COLS]
y_train, y_test = train_df["label"], test_df["label"]

print(f"Train: {X_train_after.shape}, Test: {X_test_after.shape}")
```

---

## 4. Step-by-Step Rubric Checklist (B1 → B6)

Every section below maps 1-to-1 to the course project rubric so your code and report hit every required point.

### B1. Problem Formulation
* **Task:** Supervised **Link Prediction** (Binary Classification).
* **Input:** An unordered pair of human proteins $(u, v)$ from the 10,196-protein Giant Connected Component, represented either by a 6-dimensional non-network attribute vector (**Before SNA**) or a 24-dimensional combined attribute + topological vector (**After SNA**).
* **Output:** Binary label $y \in \{0, 1\}$, where `1` indicates a high-confidence physical protein–protein interaction ($\ge 900$) and `0` indicates no physical interaction exists in STRING.

---

### B2. The Two Feature Sets (All 24 Columns Explained)

#### Set 1: Before SNA — Non-Network Biological Attributes Only (`6` columns)
Derived strictly from `9606.protein.info.v12.0.txt` (amino-acid sequence length and text description—zero graph edges used):

| Column | Meaning |
| :--- | :--- |
| `protein_size_u` | Amino-acid sequence length of protein $u$. |
| `protein_size_v` | Amino-acid sequence length of protein $v$. |
| `size_diff` | Absolute length difference $|s_u - s_v|$. |
| `size_ratio` | Bounded length ratio $\min(s_u, s_v) / \max(s_u, s_v) \in (0, 1]$. |
| `annot_tfidf_cosine` | Cosine similarity between L2-normalized TF-IDF vectors of `annotation(u)` and `annotation(v)`. |
| `shared_keywords` | Count of shared organelle/function stems (across 28 biological keywords such as *mitochondri*, *ribosom*, *spliceosom*, *kinase*, *chromatin*, *vesicl*). |

#### Set 2: After SNA — Same `6` Attributes + `18` Network Features (`24` columns total)
Every network feature below was computed **exclusively on the 41,748-edge feature graph $G_{\text{feat}}$** (with all train and test target edges removed):

| Category | Column(s) | SNA Formula / Intuition |
| :--- | :--- | :--- |
| **Shared Neighbors** | `common_neighbors` | $|\Gamma(u) \cap \Gamma(v)| = (A^2)_{uv}$ — count of shared binding partners. |
| **Normalized Overlap** | `jaccard` | $\frac{|\Gamma(u) \cap \Gamma(v)|}{|\Gamma(u) \cup \Gamma(v)|}$ — fraction of all partners shared by $u$ and $v$. |
| **Rare-Neighbor Weighting** | `adamic_adar` | $\sum_{w \in \Gamma(u) \cap \Gamma(v)} \frac{1}{\ln k_w}$ — weights shared specialist subunits higher than promiscuous hubs. |
| **Resource Suppression** | `resource_allocation` | $\sum_{w \in \Gamma(u) \cap \Gamma(v)} \frac{1}{k_w}$ — stronger penalty on high-degree shared hubs. |
| **Hub Product** | `preferential_attachment` | $k_u \times k_v$ — captures whether hub proteins preferentially bind other hubs. |
| **3-Hop PPI Paths ($L3$)** | `l3_score` | $\sum_{a,b} \frac{A_{ua} A_{ab} A_{bv}}{\sqrt{k_a k_b}}$ (Kovács et al., *Nature Comms* 2019) — captures complementary 3D binding interfaces across 3-step paths even when `common_neighbors == 0`. |
| **Graph Geodesic** | `shortest_path_dist` | Unweighted shortest-path distance $d_{G_{\text{feat}}}(u, v) \ge 2$ (always finite because $G_{\text{feat}}$ is connected). |
| **Community Homophily** | `same_community` | `1` if Louvain modularity optimization ($Q = 0.8212$ on $G_{\text{feat}}$) places $u$ and $v$ in the same biological module, else `0`. |
| **Node Centrality Pairs (`10` cols)** | `degree_sum`, `degree_diff`, `betweenness_sum`, `betweenness_diff`, `closeness_sum`, `closeness_diff`, `pagerank_sum`, `pagerank_diff`, `clustering_sum`, `clustering_diff` | Permutation-invariant pair aggregations ($f(u)+f(v)$ and $|f(u)-f(v)|$) of Part A's 5 core node metrics computed on $G_{\text{feat}}$. |

---

### B3. Model Choice & Comparison (Compare at Least 2 Models!)
Train and compare **at least two models** on both feature sets, then justify picking one as your primary model:

1. **Model 1 — Logistic Regression (`Pipeline([StandardScaler(), LogisticRegression(max_iter=1000, random_state=42)])`):**
   * *Why include it:* Fast, linear, interpretable baseline (note: always wrap in `StandardScaler()` because `preferential_attachment` reaches thousands while `pagerank_sum` is $\sim 10^{-4}$).
   * *Why it is weaker on PPI data:* Part A proved our PPI network is **scale-free ($\gamma = 2.04$)** with extreme right-skewed degree/centrality tails and non-linear threshold interactions.
2. **Model 2 (Recommended Primary Pick) — Random Forest (`RandomForestClassifier`) or Gradient Boosting (`HistGradientBoostingClassifier` / `XGBoost`):**
   * *Why pick it:* Decision-tree ensembles are invariant to monotonic feature scaling (handling heavy power-law tails naturally), capture non-linear combinations (e.g., `same_community == 1` combined with moderate `l3_score` when `common_neighbors == 0`), and expose **Gini / permutation feature importances** required for **B6**.

---

### B4. How Fair Comparison & Data Leakage Prevention Work (Explain This in Your Report!)
In your report's B4 section, state clearly how [`prepare_part_b_split.py`](prepare_part_b_split.py) guaranteed a fair, zero-leakage benchmark:
1. **Connected Spanning-Tree Anchor:** Extracted the 10,196-node, 69,580-edge Giant Component and locked a random Kruskal spanning tree (`10,195` edges) inside $G_{\text{feat}}$ so removing held-out edges never isolates any protein.
2. **3-Way Disjoint Edge Partition:** Partitioned the 69,580 true edges into `41,748` feature-graph edges ($G_{\text{feat}}$, `60%`), `13,916` training positive edges (`20%`), and `13,916` test positive edges (`20%`). Because *neither* training target edges *nor* test target edges exist inside $G_{\text{feat}}$, training and test pairs follow the exact same topological distribution (zero label leakage and zero train/test covariate shift).
3. **Clean True Negatives:** Sampled disjoint 1:1 negative pairs (`13,916` train, `13,916` test) verified absent from the raw STRING physical file at **any** confidence score ($\ge 150$), avoiding false negatives from medium-confidence biological interactions.
4. **Identical Splits & Hyperparameters:** Evaluate every model on the exact same `train_pairs.csv` $\to$ `test_pairs.csv` split (and optionally 5-fold CV on `train_pairs.csv`) for **Before SNA** vs. **After SNA**.

---

### B5. Required Evaluation Table & Plots
For your report, generate:
1. **Before vs. After SNA Comparison Table:** Report **Accuracy, Precision, Recall, F1-Score, and ROC-AUC** on `test_pairs.csv` for both models under *Before SNA* and *After SNA*, plus a column showing the **exact improvement ($\Delta = \text{After} - \text{Before}$)**.
2. **Plot 1 — ROC Curve Overlay:** Plot *Before SNA* and *After SNA* ROC curves (with AUC in the legend) on the same figure.
3. **Plot 2 — Confusion Matrices:** Side-by-side confusion matrices (*Before SNA* vs. *After SNA*) on `test_pairs.csv`.
4. **Plot 3 — Top Feature Importances:** Horizontal bar chart of the top 10–15 features from your chosen tree model on the *After SNA* feature set.

---

### B6. Required Insights Guide (How to Interpret What Your Model Learns)
Rubric B6 requires explaining *why* SNA improved performance and *what* the top features reveal about human biology:

* **1. Shared Molecular Complex Partners (`adamic_adar`, `resource_allocation`, `common_neighbors`) vs. Global Hubs (`preferential_attachment`, `pagerank_sum`):**  
  Check whether local neighborhood overlap outranks raw hub popularity. Inside human cells, multi-subunit machines (ribosomes, spliceosomes, proteasomes, nucleosomes—clustering $C = 0.4692$) assemble tightly, so sharing low-degree specialist neighbors (`adamic_adar`) is a much stronger signal of physical binding than simply being two large hubs.
* **2. 3-Hop Complementary Interfaces (`l3_score` vs. `jaccard` — Kovács et al., 2019):**  
  Unlike human friendships (where two similar people become friends via triadic closure), proteins physically dock through **complementary 3D structural interfaces** (lock-and-key). Consequently, two proteins often bind the same partners (`l3_score` > 0 across 3-hop paths) without sharing direct common neighbors! *(Bonus check: if you run `python prepare_part_b_split.py --include-hard` to test on 2-hop hard negatives, `l3_score` maintains a **13.1×** positive-to-negative ratio while `jaccard` collapses to **1.45×**!)*
* **3. Modular Pathway Homophily (`same_community`):**  
  On held-out test pairs, **81.5%** of true interacting proteins belong to the same Louvain community on $G_{\text{feat}}$, compared to only **3.0%** of random non-interacting pairs (`26.8×` enrichment)—confirming that cellular biochemistry is compartmentalized into modular pathways.
* **4. Why Before-SNA Attributes Alone Underperform:**  
  Amino-acid length (`protein_size`) is weakly informative on its own, and text annotations (`annot_tfidf_cosine`) suffer from two biological blind spots: (a) paralogous proteins with nearly identical descriptions often substitute for one another *without* physically touching, and (b) cross-functional regulators (like `TP53` or ubiquitin `UBC`) physically bind targets whose text descriptions look completely different. Network topology resolves both errors.

---

## 5. Suggested Task Split for the Part B Team

If multiple teammates are collaborating on Part B, you can divide the work cleanly with zero merge conflicts:
1. **Modeling Lead(s):** Implement Logistic Regression vs. Random Forest / Gradient Boosting on `train_pairs.csv` & `test_pairs.csv` (Before SNA vs. After SNA) + export the B5 metrics table CSV.
2. **Visualization & Diagnostics Lead(s):** Generate the 3 high-resolution (300 DPI) Part B figures: ROC Curve Overlay, Before/After Confusion Matrices, and Feature Importance Bar Chart (save into `figures/`).
3. **Insights & Final Report Lead(s):** Write sections B1–B6, interpret feature importances using Section 4.B6 above, and merge Part A ([Project_Report_PartA_Human_PPI_Network.pdf](Project_Report_PartA_Human_PPI_Network.pdf)) + Part B into the final submission PDF (`"Project Report Human PPI Network.pdf"`).
