# Human Physical Protein–Protein Interaction (PPI) Network — SNA & Machine Learning

**Course:** Introduction to Social Networks — Alexandria University, Faculty of Computers & Data Science (FCDS)  
**Dataset:** [STRING Database v12.5](https://string-db.org/) — *Homo sapiens* (`9606`) Physical Subnetwork (Highest Confidence $\ge 900$)

> ### 🚀 **Part B Team — Start Here!**
> * **Zero prior context?** Read **[`PART_B_GUIDE.md`](PART_B_GUIDE.md)** first—it explains the whole project in 60 seconds, walks through **Rubric B1–B6**, and includes a 15-line starter script.
> * **Your ML Data (Already Split & Zero-Leakage):** Load **`data/part_b/train_pairs.csv`** (`27,832` rows) and **`data/part_b/test_pairs.csv`** (`27,832` rows). Both contain all **6 Before-SNA** and **24 After-SNA** features ready to train.
> * **Complete Part A Report (10 Pages):** Open **[`Project_Report_PartA_Human_PPI_Network.pdf`](Project_Report_PartA_Human_PPI_Network.pdf)**.

---

## 1. Core Interactome Communities (Cytoscape — Top 300 Hubs, Louvain $Q = 0.8146$)

![Human Physical PPI Communities](figures/fig5_cytoscape_communities.png)

Purely from graph topology (without biological labels), **Louvain Modularity Optimization ($Q = 0.8146$)** automatically separates the core human interactome into real cellular molecular machines:
- **Orange (Top Center):** Chromatin, Histone Nucleosome & Ubiquitin–DNA Repair Core (`H2A/H2B/H3/H4`, `UBC`, `RPS27A`, `PCNA`)
- **Mint-Teal (Right):** Cytosolic Ribosome (`RPL9`, `RPL15`, `RPS6`, `RPL27`, `NPM1`)
- **Purple (Upper Right):** Mitochondrial Ribosome & Respiratory Chain (`MRPS30`, `MRPL42`, `MRPL52`, `NDUFAB1`)
- **Lime-Green (Bottom):** The Spliceosome (`SF3B1`, `SF3B3`, `SNRNP200`, `PRPF31`)
- **Red-Orange (Mid-Left):** Growth-Factor Signaling & Neuronal Tau Pathway (`EGFR`, `GRB2`, `MAPT`, `PIK3R1`)
- **Bright-Green (Lower-Left):** TRiC/CCT Chaperonin Folding Complex (`CCT2`–`CCT7`, `TCP1`, `HSP90AB1`)
- **Blue (Center):** RNA Polymerase II Transcription Complex (`POLR2A`, `TAF4`–`TAF9`, `GTF2B`, `MED1`)

---

## 2. Key Part A Findings (Full Interactome: 11,442 Proteins, 70,797 Physical Links)

| Metric | Value | Scientific / SNA Interpretation |
| :--- | :--- | :--- |
| **Nodes ($N$) / Edges ($E$)** | **11,442** / **70,797** | Simple, undirected, highest-confidence ($\ge 900$) physical binding graph |
| **Density ($D$) / Sparsity** | **0.001082** / **99.89% zeros** | Sparse $11,442 \times 11,442$ symmetric CSR adjacency matrix |
| **Average / Median / Max Degree** | **12.37** / **5.0** / **292** | Handshaking verified: $\sum k_i = 2E = 141,594$ |
| **Scale-Free Exponent ($\gamma$)** | **$\gamma_{\text{OLS}} = 2.038$** ($R^2 = 0.915$) | Discrete MLE ($k_{\min}=5$): $\hat{\gamma}=1.823$; KS-tail ($k_{\min}=42$): $\hat{\gamma}=3.489$ |
| **Connected Components** | **443** (Giant: **10,196**, **89.11%**) | Plus 438 isolated small complexes (e.g., `FLRT3—ADGRL3—TENM2` synaptic triad) |
| **Bridges / Articulation Points** | **2,228** / **1,524** | Structural bottlenecks & single-point-of-failure proteins |
| **Exact Diameter / Avg Path Length** | **16 hops** / **4.9764 hops** | Computed via exact BFS on the Giant Component (`scipy.sparse.csgraph`) |
| **Small-World & Triangles** | **$C = 0.4692$** (**467,701** $\Delta$) | **351× higher clustering** than random; Watts–Strogatz $\sigma = 257.2 \gg 1$ |
| **Assortativity / Max $k$-Core** | **$r = +0.2927$** / **$k_{\max} = 53$** | Positive hub-to-hub core & hierarchical modularity $C(k) \sim k^{-0.42}$ |
| **Louvain Communities / Modularity** | **495** / **$Q = 0.8146$** | Strong modular organization validated objectively via c-TF-IDF enrichment |

### Centrality Leaders
- **#1 Closeness & Harmonic Closeness:** `TP53` (`0.2855` / `0.3205`) — Tumor suppressor p53 sits at the geometric center of the human interactome.
- **#1–#3 Degree Super-Hubs:** `RPS27A` (`292`), `UBC` (`274`), `UBA52` (`244`) — Universal Ubiquitin–Ribosomal recycling hubs.
- **#1 PageRank Regulator:** `GNB1` (`0.00217`) — G-protein signaling switch bridging membrane receptors.
- **Top Betweenness Bridges:** `NUDCD1` (`0.0959`), `TP53` (`0.0533`), `EGFR` (`0.0505`), `MAPT` (`0.0425`, Alzheimer's Tau protein).

![Degree Distribution](figures/fig1_degree_distribution.png)

---

## 3. Clean Repository Map

```text
├── README.md                                  # Project overview, Part A summary & navigation
├── PART_B_GUIDE.md                            # ★ Complete onboarding & B1–B6 playbook for Part B team ★
├── Project_Report_PartA_Human_PPI_Network.pdf # 10-page Part A report (all metrics, plots & split contract)
├── requirements.txt                           # Python dependencies
├── clean_data.py                              # Step 1: Raw STRING -> simple undirected PPI graph
├── part_a_analysis.py                         # Step 2: Part A SNA metrics, centralities, Louvain & figures
├── prepare_part_b_split.py                    # Step 3: Zero-leakage Part B train/test split & 24 features
├── build_part_a_report_pdf.py                 # Step 4: Builds the 10-page Part A PDF report
├── data/
│   ├── clean_human_ppi.csv                    # Full cleaned undirected edge list (11,442 nodes, 70,797 edges)
│   ├── clean_protein_metadata.csv             # Protein HGNC symbols, amino-acid sizes & text annotations
│   └── part_b/                                # ★ Part B Zero-Leakage Machine Learning Dataset ★
│       ├── train_pairs.csv                    # 27,832 training pairs (+13,916 / -13,916) + 24 features
│       ├── test_pairs.csv                     # 27,832 held-out test pairs (+13,916 / -13,916) + 24 features
│       ├── feature_graph_edges.csv            # Connected 60% message-passing graph G_feat (41,748 edges)
│       ├── node_features_feature_graph.csv    # Per-node SNA features computed strictly on G_feat
│       └── split_manifest.json                # Exact Before/After SNA column lists & passed leakage checks
├── output/                                    # Part A Full-Network Analytical Outputs
│   ├── part_a_node_metrics.csv                # Full-graph Part A node centralities & communities (11,442 rows)
│   ├── part_a_summary_report.txt              # Complete Part A statistics & Top-10 centrality tables
│   ├── part_a_metrics.json                    # Machine-readable Part A metrics & c-TF-IDF community terms
│   └── top300_core_ppi.graphml                # Native 1-click Cytoscape file (Top-300 hubs + attributes)
├── figures/                                   # 300-DPI Analytical & Cytoscape Figures (fig1–fig6)
│   ├── fig1_degree_distribution.png           # Linear + Log-Log Power-Law fit (OLS + discrete KS/MLE)
│   ├── fig2_top_centralities.png              # Top 10 proteins across 4 centralities
│   ├── fig3_community_sizes.png               # Top 15 Louvain communities (Q = 0.8146)
│   ├── fig4_adjacency_heatmap.png             # Symmetric 15x15 binary adjacency submatrix
│   ├── fig5_cytoscape_communities.png         # Cytoscape force-directed visualization
│   └── fig6_paths_and_clustering.png          # Exact GCC hop distribution & hierarchical C(k) scaling
└── tests/
    └── test_pipeline_outputs.py               # Automated verification of Part A & Part B zero-leakage split
```

---

## 4. Setup & Verification

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Verify all Part A & Part B files and zero-leakage checks (< 1 second):**
   ```bash
   python -m unittest discover -s tests -v
   ```
3. *(Optional — only if regenerating Part A or the Part B split from scratch)*:
   ```bash
   python part_a_analysis.py
   python prepare_part_b_split.py
   python build_part_a_report_pdf.py
   ```
   *(Note: `clean_data.py` and `prepare_part_b_split.py` only need raw `9606.protein.physical.links.v12.5.txt` and `9606.protein.info.v12.0.txt` from [STRING](https://string-db.org/cgi/download) if rebuilding from raw dumps; all cleaned & split CSVs are already committed in `data/`.)*
