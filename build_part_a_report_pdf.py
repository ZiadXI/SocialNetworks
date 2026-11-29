"""Build polished, submission-ready Part A Project Report PDF.
Output: d:/SocialNetworks/Project_Report_PartA_Human_PPI_Network.pdf
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image as PILImage
from PIL import ImageChops
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = Path(__file__).resolve().parent
FIG_DIR = BASE_DIR / "figures"
OUT_PDF = BASE_DIR / "Project_Report_PartA_Human_PPI_Network.pdf"

# Brand palette (Clean academic navy & teal)
NAVY = colors.HexColor("#1A365D")
TEAL = colors.HexColor("#2B6CB0")
ACCENT_BG = colors.HexColor("#EBF8FF")
WARN_BG = colors.HexColor("#FFFBEB")
WARN_BORDER = colors.HexColor("#D69E2E")
CODE_BG = colors.HexColor("#F7FAFC")
GRID_GRAY = colors.HexColor("#CBD5E0")
HEADER_BG = colors.HexColor("#E2E8F0")
ALT_ROW = colors.HexColor("#F8FAFC")
TEXT_DARK = colors.HexColor("#1A202C")
TEXT_MUTED = colors.HexColor("#4A5568")


def trim_whitespace(img_path: Path, out_path: Path, pad: int = 24) -> Path:
    """Trim excess white margins around Cytoscape export for sharper full-width rendering."""
    im = PILImage.open(img_path).convert("RGB")
    bg = PILImage.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg)
    bbox = diff.getbbox()
    if bbox:
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(im.width, bbox[2] + pad)
        y1 = min(im.height, bbox[3] + pad)
        im = im.crop((x0, y0, x1, y1))
    im.save(out_path, format="PNG")
    return out_path


def scaled_image(img_path: Path, max_w: float, max_h: float) -> Image:
    """Return a ReportLab Image preserving exact aspect ratio within (max_w, max_h)."""
    with PILImage.open(img_path) as im:
        w, h = im.size
    ratio = min(max_w / w, max_h / h)
    return Image(str(img_path), width=w * ratio, height=h * ratio)


class NumberedCanvas(canvas.Canvas):
    """Canvas with clean header and Page X of Y footer (skipping header on Page 1)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_decorations(self, page_count: int):
        page_num = self._pageNumber
        width, height = A4
        self.saveState()

        # Subtle header on pages >= 2
        if page_num > 1:
            self.setStrokeColor(GRID_GRAY)
            self.setLineWidth(0.5)
            self.line(42, height - 38, width - 42, height - 38)
            self.setFont("Helvetica", 8)
            self.setFillColor(TEXT_MUTED)
            self.drawString(42, height - 32, "FCDS — Introduction to Social Networks | Final Project Report (Part A)")
            self.drawRightString(width - 42, height - 32, "Human Physical PPI Network (STRING v12.5)")

        # Footer on all pages
        self.setStrokeColor(GRID_GRAY)
        self.setLineWidth(0.5)
        self.line(42, 38, width - 42, 38)
        self.setFont("Helvetica", 8)
        self.setFillColor(TEXT_MUTED)
        self.drawString(42, 26, "Alexandria University — Faculty of Computers & Data Science (Fall 2026-2027)")
        self.drawRightString(width - 42, 26, f"Page {page_num} of {page_count}")
        self.restoreState()


def build_report() -> None:
    metrics = json.loads((BASE_DIR / "output" / "part_a_metrics.json").read_text(encoding="utf-8"))
    split = json.loads((BASE_DIR / "data" / "part_b" / "split_manifest.json").read_text(encoding="utf-8"))

    # Use trimmed Cytoscape figure directly (idempotent whitespace trim in-place)
    cyto_cropped = trim_whitespace(
        FIG_DIR / "fig5_cytoscape_communities.png",
        FIG_DIR / "fig5_cytoscape_communities.png",
        pad=25,
    )

    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=50,
        bottomMargin=50,
        title="Project Report - Human Physical PPI Network (Part A)",
        author="Ziad Kassem",
    )

    styles = getSampleStyleSheet()
    content_w = A4[0] - 84  # ~511 pt

    # Typography styles
    banner_uni = ParagraphStyle(
        "BannerUni", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=9, textColor=colors.HexColor("#BEE3F8"), alignment=TA_LEFT, spaceAfter=3
    )
    banner_title = ParagraphStyle(
        "BannerTitle", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=15.5, leading=19.5, textColor=colors.white, alignment=TA_LEFT, spaceAfter=4
    )
    banner_sub = ParagraphStyle(
        "BannerSub", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9.5, leading=13, textColor=colors.HexColor("#E2E8F0"), alignment=TA_LEFT
    )
    h1 = ParagraphStyle(
        "H1", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=12.5, leading=16, textColor=NAVY, spaceBefore=8, spaceAfter=4
    )
    h2 = ParagraphStyle(
        "H2", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=10.2, leading=13.5, textColor=TEAL, spaceBefore=6, spaceAfter=3
    )
    body = ParagraphStyle(
        "Body", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9.2, leading=13.2, textColor=TEXT_DARK, alignment=TA_JUSTIFY, spaceAfter=4.5
    )
    bullet = ParagraphStyle(
        "Bullet", parent=body, leftIndent=14, firstLineIndent=-8, spaceAfter=3
    )
    caption = ParagraphStyle(
        "Caption", parent=styles["Normal"], fontName="Helvetica-Oblique",
        fontSize=8.3, leading=11.5, textColor=TEXT_MUTED, alignment=TA_CENTER, spaceBefore=3, spaceAfter=6
    )
    tbl_hdr = ParagraphStyle(
        "TblHdr", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.4, leading=10.5, textColor=NAVY
    )
    tbl_cell = ParagraphStyle(
        "TblCell", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.2, leading=10.8, textColor=TEXT_DARK
    )
    callout_text = ParagraphStyle(
        "Callout", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.7, leading=12.4, textColor=TEXT_DARK, alignment=TA_JUSTIFY
    )
    code_style = ParagraphStyle(
        "CodeBlock", parent=styles["Code"], fontName="Courier",
        fontSize=7.4, leading=9.6, textColor=colors.HexColor("#1A202C"),
        backColor=CODE_BG, leftIndent=6, rightIndent=6
    )

    def make_callout(html_text: str, bg=ACCENT_BG, border=TEAL) -> Table:
        t = Table([[Paragraph(html_text, callout_text)]], colWidths=[content_w])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LINEBEFORE", (0, 0), (0, -1), 3.0, border),
            ("BOX", (0, 0), (-1, -1), 0.4, GRID_GRAY),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        return t

    def styled_table(data, col_widths) -> Table:
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("GRID", (0, 0), (-1, -1), 0.45, GRID_GRAY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
        ]))
        return t

    story = []

    # =========================================================================
    # PAGE 1: COVER BANNER, TEAM METADATA, PROBLEM STATEMENT & DATASET
    # =========================================================================
    banner = Table(
        [[
            Paragraph("ALEXANDRIA UNIVERSITY  |  FACULTY OF COMPUTERS & DATA SCIENCE (FCDS)", banner_uni),
        ], [
            Paragraph("Introduction to Social Networks — Final Project Report (Part A)", banner_title),
        ], [
            Paragraph("Social Network Analysis of the Human Physical Protein-Protein Interaction Network (STRING v12.5)", banner_sub),
        ]],
        colWidths=[content_w],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (0, 0), 12),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
        ("TOPPADDING", (0, 1), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -2), 1),
    ]))
    story.append(banner)
    story.append(Spacer(1, 5))

    # Student / Group Info Table
    meta_rows = [
        [Paragraph("<b>Role / Section</b>", tbl_hdr), Paragraph("<b>Student Name</b>", tbl_hdr), Paragraph("<b>Student ID</b>", tbl_hdr), Paragraph("<b>Group / Track</b>", tbl_hdr)],
        [Paragraph("Part A — SNA Pipeline & Metrics", tbl_cell), Paragraph("Ziad Kassem", tbl_cell), Paragraph("[Enter ID]", tbl_cell), Paragraph("[Enter Group]", tbl_cell)],
        [Paragraph("Part A — Visualization & Report", tbl_cell), Paragraph("[Teammate Name]", tbl_cell), Paragraph("[Enter ID]", tbl_cell), Paragraph("[Enter Group]", tbl_cell)],
        [Paragraph("Course Instructor", tbl_cell), Paragraph("Dr. Reem Essameldin Ebrahim", tbl_cell), Paragraph("Term: Fall 2026-2027", tbl_cell), Paragraph("Dataset: Human PPI", tbl_cell)],
    ]
    story.append(styled_table(meta_rows, [145, 145, 110, 111]))
    story.append(Spacer(1, 5))

    # Section 1: Problem Statement
    story.append(Paragraph("1. Problem Statement: Purpose, Inputs & Outputs", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=4))
    story.append(Paragraph(
        "<b>Program Objective:</b> Apply formal Social Network Analysis (SNA) to the <b>Human Physical Protein-Protein "
        "Interaction (PPI) Network</b> to quantify its global topology, identify hub and bridge regulators via centralities, "
        "uncover functional complexes via modularity optimization, and export a zero-leakage ML split for Part B.",
        body,
    ))
    io_rows = [
        [Paragraph("<b>Component</b>", tbl_hdr), Paragraph("<b>Specification</b>", tbl_hdr)],
        [Paragraph("<b>Inputs</b>", tbl_cell), Paragraph(
            "1. <font name='Courier'>9606.protein.physical.links.v12.5.txt</font> (1,296,490 directed rows = 648,245 unique undirected physical pairs, scores 150–999).<br/>"
            "2. <font name='Courier'>9606.protein.info.v12.0.txt</font> (19,699 human protein records: Ensembl IDs, HGNC symbols, <font name='Courier'>protein_size</font>, annotations).", tbl_cell)],
        [Paragraph("<b>Outputs</b>", tbl_cell), Paragraph(
            "1. <font name='Courier'>clean_human_ppi.csv</font> (11,442 nodes, 70,797 edges) &amp; <font name='Courier'>part_a_node_metrics.csv</font> (11,442 x 17 Part A node table).<br/>"
            "2. <font name='Courier'>data/part_b/</font> — Leakage-free link-prediction split (<font name='Courier'>G_feat</font>, 55,664 train/test pairs, 6 Before + 18 SNA features).<br/>"
            "3. Native Cytoscape GraphML (<font name='Courier'>top300_core_ppi.graphml</font>) &amp; six 300-DPI figures (<font name='Courier'>fig1</font>–<font name='Courier'>fig6</font>).", tbl_cell)],
    ]
    story.append(styled_table(io_rows, [85, content_w - 85]))
    story.append(Spacer(1, 4))

    # Section 2: Dataset Description & Preprocessing
    story.append(Paragraph("2. Dataset Description & Data Engineering Pipeline", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=4))
    story.append(Paragraph(
        "<b>Source &amp; Biological Context:</b> Obtained from <b>STRING v12.5</b> (SIB / EMBL) for <i>Homo sapiens</i> "
        "(Taxonomy ID: <b>9606</b>). Unlike broad functional-association graphs, we selected the <b>physical subnetwork</b>, "
        "where an edge represents evidence of direct binding or shared physical complex membership (e.g., TP53–MDM2), "
        "scored from 150 to 999 across experimental (AP-MS, yeast two-hybrid) and curated complex channels.",
        body,
    ))
    story.append(Paragraph("<b>Four-Stage Preprocessing Performed in <font name='Courier'>clean_data.py</font>:</b>", h2))
    story.append(Paragraph("&#8226; <b>1. Highest-Confidence Filtering (Score &gt;= 900):</b> Out of 648,245 unique physical pairs (430,638 at &gt;= 400; 145,815 at &gt;= 700), filtering to STRING's <i>Highest Confidence</i> tier (&gt;= 900) retains the <b>70,797</b> gold-standard physical interactions (10.9%).", bullet))
    story.append(Paragraph("&#8226; <b>2. Human-Readable Gene Symbol Mapping:</b> Mapped Ensembl protein IDs (<font name='Courier'>9606.ENSP...</font>) to official HGNC gene symbols (<b>TP53</b>, <b>EGFR</b>, <b>MAPT</b>) with zero unmapped IDs or symbol collisions.", bullet))
    story.append(Paragraph("&#8226; <b>3. Symmetric Reverse-Edge Deduplication:</b> STRING lists undirected physical links in both directions (<font name='Courier'>A-&gt;B</font> and <font name='Courier'>B-&gt;A</font>). Canonical sorting <font name='Courier'>(min(u,v), max(u,v))</font> prevents multigraph degree/density doubling and illegal C_i &gt; 1.", bullet))
    story.append(Paragraph("&#8226; <b>4. Self-Loop Pruning (Simple Graph Enforcement):</b> Removed <font name='Courier'>source == target</font> edges (rationale in Page 2 note).", bullet))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 2: SELF-LOOPS NOTE, TOOLS, LIBRARIES & CODE ARCHITECTURE
    # =========================================================================
    story.append(make_callout(
        "<b>Methodological Note on Self-Loops (Biology vs. SNA Math):</b> In human biochemistry, self-loops represent "
        "<b>homodimerization</b> (e.g., four identical TP53 proteins binding into an active tetramer). However, classical "
        "network science metrics taught in Lectures 1–5—specifically Local Clustering Coefficient C_i = 2e_i / [k_i(k_i-1)], "
        "shortest paths (d(u,u) = 0), and Euler's Handshaking Lemma—require a strict <b>Simple Graph</b> (no self-loops, "
        "no parallel edges). Pruning self-loops prevents self-referential neighbor distortion while preserving full "
        "inter-protein structural fidelity.",
        bg=WARN_BG, border=WARN_BORDER,
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph("3. Tools, Libraries & Code Implementation", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "To achieve both high-precision mathematical computation on all 11,442 nodes and publication-quality visual "
        "exploration, we combined a reproducible <b>Python analytical pipeline</b> with <b>Cytoscape</b> via native "
        "GraphML data exchange.",
        body,
    ))

    tools_rows = [
        [Paragraph("<b>Tool / Library</b>", tbl_hdr), Paragraph("<b>Version / Role</b>", tbl_hdr), Paragraph("<b>Key Functions &amp; Attributes Used</b>", tbl_hdr)],
        [Paragraph("<b>Cytoscape</b>", tbl_cell), Paragraph("Desktop GUI (SNA Visuals)", tbl_cell), Paragraph("Native GraphML import (<font name='Courier'>top300_core_ppi.graphml</font>), Prefuse Force-Directed Layout, Style mapping (Discrete Rainbow on <font name='Courier'>community_id</font>, Continuous Size on <font name='Courier'>degree</font>, Edge Transparency = 60).", tbl_cell)],
        [Paragraph("<b>NetworkX</b>", tbl_cell), Paragraph("Python v3.3 (Graph Engine)", tbl_cell), Paragraph("<font name='Courier'>nx.Graph()</font>, <font name='Courier'>density</font>, <font name='Courier'>clustering</font>, <font name='Courier'>transitivity</font>, <font name='Courier'>connected_components</font>, <font name='Courier'>bridges</font>, <font name='Courier'>articulation_points</font>, <font name='Courier'>degree_centrality</font>, <font name='Courier'>betweenness_centrality(k=500)</font>, <font name='Courier'>pagerank</font>, <font name='Courier'>louvain_communities</font>, <font name='Courier'>modularity</font>, <font name='Courier'>write_graphml</font>.", tbl_cell)],
        [Paragraph("<b>SciPy</b>", tbl_cell), Paragraph("Sparse CSR &amp; BFS", tbl_cell), Paragraph("<font name='Courier'>scipy.sparse.csr_matrix</font>, <font name='Courier'>csgraph.shortest_path</font>, and <font name='Courier'>special.zeta</font> for exact GCC Diameter/Path Length, Closeness, discrete Power-Law KS/MLE, and fast matrix path products (<font name='Courier'>A², L3</font>).", tbl_cell)],
        [Paragraph("<b>Scikit-Learn</b>", tbl_cell), Paragraph("Text &amp; ML Prep", tbl_cell), Paragraph("<font name='Courier'>CountVectorizer</font> / <font name='Courier'>TfidfVectorizer</font> for data-driven community keyword enrichment (Part A) and L2-normalized annotation TF-IDF cosine similarity (Part B Before-SNA baseline).", tbl_cell)],
        [Paragraph("<b>Pandas / NumPy</b>", tbl_cell), Paragraph("Data &amp; Numerical Math", tbl_cell), Paragraph("Symmetric edge deduplication, HGNC mapping, log-log &amp; MLE power-law estimation, and exporting leakage-free <font name='Courier'>data/part_b/*.csv</font> matrices.", tbl_cell)],
        [Paragraph("<b>Matplotlib / Seaborn</b>", tbl_cell), Paragraph("300 DPI Statistical Plots", tbl_cell), Paragraph("Degree distributions (OLS + MLE), shortest-path &amp; C(k) scaling, 4-panel centrality bars, Louvain community sizes, and binary adjacency heatmap.", tbl_cell)],
    ]
    story.append(styled_table(tools_rows, [90, 115, content_w - 205]))
    story.append(Spacer(1, 5))

    story.append(Paragraph("3.1 Algorithmic Scaling on 11,442 Nodes &amp; 70,797 Edges", h2))
    story.append(Paragraph(
        "Computing all-pairs shortest paths and centralities in pure Python loops across 11,442 nodes (~65.5M pairs) is slow. "
        "We achieved full mathematical rigor in ~85 seconds on a standard laptop by storing the graph as a <b>CSR sparse "
        "matrix</b>, running chunked C-level unweighted BFS (<font name='Courier'>scipy.sparse.csgraph.shortest_path</font>, "
        "batch size 500) to obtain <b>exact Diameter (16)</b>, <b>exact Average Path Length (4.9764)</b>, <b>Wasserman-Faust "
        "Closeness</b>, and <b>Harmonic Closeness</b>, and running Brandes' algorithm with 500 random pivots "
        "(<font name='Courier'>k=500, seed=42</font>) for reproducible global Betweenness rankings.",
        body,
    ))

    story.append(Paragraph("3.2 Core Pipeline Code Excerpts (<font name='Courier'>clean_data.py</font>, <font name='Courier'>part_a_analysis.py</font>, <font name='Courier'>prepare_part_b_split.py</font>)", h2))
    code_excerpt = """# 1. Undirected Simple-Graph Construction (clean_data.py)
clean = links_df[links_df["combined_score"] >= 900].copy()
clean["source"], clean["target"] = clean["protein1"].map(id_map), clean["protein2"].map(id_map)
clean = clean.dropna(subset=["source", "target"]).query("source != target")        # Prune self-loops
clean["u"], clean["v"] = clean[["source","target"]].min(axis=1), clean[["source","target"]].max(axis=1)
edges = clean.drop_duplicates(subset=["u", "v"])[["u", "v", "combined_score"]]     # 70,797 unique links

# 2. Exact Sparse BFS, Centralities & Louvain Modularity (part_a_analysis.py)
adj = nx.to_scipy_sparse_array(G, nodelist=node_list, weight=None, format="csr")
dist_batch  = shortest_path(adj, directed=False, unweighted=True, indices=batch)   # Exact C-level BFS
betweenness = nx.betweenness_centrality(G, k=500, normalized=True, seed=42)
communities = sorted(nx.community.louvain_communities(G, weight=None, seed=42), key=len, reverse=True)

# 3. Leakage-Free Spanning-Tree Split & L3 Path Scoring on G_feat Only (prepare_part_b_split.py)
tree = {canon(u, v) for u, v in nx.minimum_spanning_edges(G_lcc, weight="rand_w", data=False)}
M = (A_feat @ d_inv_sqrt @ A_feat @ d_inv_sqrt).tocsr()                            # Kovacs L3 operator"""
    code_box = Table([[Preformatted(code_excerpt, code_style)]], colWidths=[content_w])
    code_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, GRID_GRAY),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(code_box)

    story.append(PageBreak())

    # =========================================================================
    # PAGE 3: GRAPH & MATRIX REPRESENTATIONS
    # =========================================================================
    story.append(Paragraph("4. Part A Results — Graph & Matrix Representations", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "The cleaned Human Physical PPI network is formally represented as a simple, undirected, weighted graph "
        "<b>G = (V, E)</b> with <b>N = 11,442</b> protein vertices and <b>E = 70,797</b> physical interaction edges.",
        body,
    ))

    rep_rows = [
        [Paragraph("<b>Representation Property</b>", tbl_hdr), Paragraph("<b>Measured Value</b>", tbl_hdr), Paragraph("<b>Course Formula / Interpretation</b>", tbl_hdr)],
        [Paragraph("Nodes (N) / Edges (E)", tbl_cell), Paragraph("11,442 / 70,797", tbl_cell), Paragraph("Undirected simple graph (no self-loops, no multi-edges)", tbl_cell)],
        [Paragraph("Max Possible Edges (E_max)", tbl_cell), Paragraph("65,453,961", tbl_cell), Paragraph("N(N - 1) / 2 = 11,442 x 11,441 / 2", tbl_cell)],
        [Paragraph("Network Density (D)", tbl_cell), Paragraph("0.001082 (0.108%)", tbl_cell), Paragraph("D = 2E / [N(N - 1)] — Extremely sparse biological wiring", tbl_cell)],
        [Paragraph("Adjacency Matrix Shape", tbl_cell), Paragraph("11,442 x 11,442", tbl_cell), Paragraph("Symmetric (A_ij = A_ji); 99.8918% zero entries (sparse matrix)", tbl_cell)],
    ]
    story.append(styled_table(rep_rows, [140, 125, content_w - 265]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("4.1 Sample Edge List &amp; Adjacency List (Top 5 Super-Hubs)", h2))
    el_al_rows = [
        [Paragraph("<b>Sample Edge List (<font name='Courier'>clean_human_ppi.csv</font>)</b>", tbl_hdr), Paragraph("<b>Sample Adjacency List (Top 5 Hubs — First 6 Neighbors)</b>", tbl_hdr)],
        [
            Paragraph(
                "<font name='Courier' size='7.8'>"
                "source, target, confidence_score<br/>"
                "ARF4, ARF5, 999<br/>"
                "FKBP4, HSP90AA1, 999<br/>"
                "FKBP4, NR3C1, 996<br/>"
                "GGA3, M6PR, 972<br/>"
                "ARF1, ARF5, 963</font>", tbl_cell
            ),
            Paragraph(
                "<font name='Courier' size='7.8'>"
                "<b>RPS27A</b> (k=292): ABCE1, ACTB, ACTG1, ADRM1, AEBP2, AMFR, ...<br/>"
                "<b>UBC</b>    (k=274): ACTB, ACTG1, ADRM1, AEBP2, AMFR, ANAPC11, ...<br/>"
                "<b>UBA52</b>  (k=244): ACTB, ACTG1, ADRM1, AEBP2, AMFR, ANAPC2, ...<br/>"
                "<b>NUDCD1</b> (k=228): AARS2, ABCC9, ABCD3, ACACA, ACLY, AGO1, ...<br/>"
                "<b>TP53</b>   (k=225): ABL1, ATF3, ATM, ATR, AURKA, AURKB, ...</font>", tbl_cell
            ),
        ],
    ]
    story.append(styled_table(el_al_rows, [185, content_w - 185]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("4.2 Binary Adjacency Matrix Representation (Top 15 Hubs)", h2))
    story.append(scaled_image(FIG_DIR / "fig4_adjacency_heatmap.png", max_w=content_w * 0.72, max_h=305))
    story.append(Paragraph(
        "<b>Figure 1 (Matrix Representation):</b> Binary adjacency submatrix A of the top 15 hub proteins. "
        "Notice two key course axioms verified visually: (1) all main-diagonal entries are <b>0</b> (confirming zero self-loops), "
        "and (2) the matrix is perfectly <b>symmetric</b> across the diagonal (A_ij = A_ji, confirming an undirected graph). "
        "The dense blue block among RPS27A, UBC, UBA52, UBB, and histones (H4C6, H3C1) visually exposes their tightly "
        "coupled core complex.",
        caption,
    ))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 4: NODE DEGREES, DEGREE DISTRIBUTION & SCALE-FREE STRUCTURE
    # =========================================================================
    story.append(Paragraph("5. Node Degrees, Average Degree & Scale-Free Structure", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))

    deg_rows = [
        [Paragraph("<b>Degree Metric</b>", tbl_hdr), Paragraph("<b>Value</b>", tbl_hdr), Paragraph("<b>Formula / Verification</b>", tbl_hdr)],
        [Paragraph("Sum of All Node Degrees", tbl_cell), Paragraph("141,594", tbl_cell), Paragraph("Euler's Handshaking Lemma: Sum(k_i) = 2E = 2(70,797) = 141,594", tbl_cell)],
        [Paragraph("Average Degree (&lt;k&gt;)", tbl_cell), Paragraph("12.3749", tbl_cell), Paragraph("&lt;k&gt; = 2E / N = 141,594 / 11,442", tbl_cell)],
        [Paragraph("Median / Min / Max Degree", tbl_cell), Paragraph("5.0 / 1 / 292", tbl_cell), Paragraph("Strong right-skew: Mean (12.37) is 2.5x larger than Median (5.0)", tbl_cell)],
        [Paragraph("Power-Law Slope (Log-Log OLS)", tbl_cell), Paragraph("gamma = 2.038", tbl_cell), Paragraph("Log-Log regression on k &gt;= 5: R² = 0.915 (Scale-Free regime 2 &lt; gamma &lt; 3)", tbl_cell)],
        [Paragraph("Discrete Power-Law MLE (Clauset)", tbl_cell), Paragraph("1.823 (k&gt;=5) / 3.489 (KS)", tbl_cell), Paragraph("Clauset-Shalizi-Newman MLE: k_min=5 (n=6,010, SE=0.011); KS-optimal k_min=42 (D=0.037)", tbl_cell)],
        [Paragraph("Assortativity (r) / Max k-Core", tbl_cell), Paragraph("r = +0.2927 / k_max = 53", tbl_cell), Paragraph("Positive degree assortativity &amp; deep 53-core driven by multi-subunit molecular complexes", tbl_cell)],
    ]
    story.append(styled_table(deg_rows, [145, 110, content_w - 255]))
    story.append(Spacer(1, 6))

    story.append(scaled_image(FIG_DIR / "fig1_degree_distribution.png", max_w=content_w, max_h=225))
    story.append(Paragraph(
        "<b>Figure 2 (Degree Distribution P(k)):</b> Left — Linear histogram up to the 99th percentile showing extreme right "
        "skewness (median k = 5 vs. max k = 292). Right — Log-Log distribution overlaying both the k &gt;= 5 log-log OLS fit "
        "(gamma = 2.04, R² = 0.92) and the KS-selected discrete Hurwitz-zeta MLE tail fit (k_min = 42, gamma = 3.49, KS D = 0.037).",
        caption,
    ))
    story.append(Spacer(1, 4))

    story.append(make_callout(
        "<b>Biological &amp; Theoretical Insight (Lecture 5 — Scale-Free Networks):</b> Unlike an Erdos-Renyi random graph "
        "(which produces a symmetric bell-shaped Poisson distribution), the human physical interactome is strongly "
        "<b>scale-free</b> (gamma = 2.04, strictly inside Barabasi's ultra-small regime 2 &lt; gamma &lt; 3). This topology "
        "provides an evolutionary advantage called <i>robustness against random failure</i>: random genetic mutations usually "
        "hit low-degree peripheral proteins (degree 1–5) without collapsing the cell. Conversely, the cell exhibits "
        "<i>targeted hub vulnerability</i> (the <b>Centrality-Lethality Rule</b>): mutations hitting top hubs such as "
        "<b>TP53</b> (k = 225) or <b>EGFR</b> (k = 194) disrupt hundreds of interactions simultaneously, driving cancer."
    ))

    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 6 (STARTS ON PAGE 5 FOR CLEAN LAYOUT)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("6. Connectivity, Special Graphs & Small-World Verification", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))

    conn_rows = [
        [Paragraph("<b>Connectivity / Structural Property</b>", tbl_hdr), Paragraph("<b>Measured Value</b>", tbl_hdr), Paragraph("<b>Topological &amp; Biological Meaning</b>", tbl_hdr)],
        [Paragraph("Total Connected Components (s)", tbl_cell), Paragraph("443 components", tbl_cell), Paragraph("Network is disconnected overall (full-graph diameter = infinity)", tbl_cell)],
        [Paragraph("Giant Connected Component (GCC)", tbl_cell), Paragraph("10,196 nodes (89.11%)", tbl_cell), Paragraph("Contains 69,580 edges (98.3% of all physical links in the cell)", tbl_cell)],
        [Paragraph("Small Isolated Complexes (size 2–10)", tbl_cell), Paragraph("438 components", tbl_cell), Paragraph("272 isolated dyads (K_2 pairs) + 98 triads (size 3) + 68 modules", tbl_cell)],
        [Paragraph("Bridge Edges (Cut-Edges)", tbl_cell), Paragraph("2,228 bridges", tbl_cell), Paragraph("Edges not lying on any cycle; removal disconnects components", tbl_cell)],
        [Paragraph("Articulation Points (Cut-Vertices)", tbl_cell), Paragraph("1,524 proteins", tbl_cell), Paragraph("Single-point-of-failure proteins whose knockout fragments pathways", tbl_cell)],
        [Paragraph("Exact Diameter (Giant Component)", tbl_cell), Paragraph("16 hops", tbl_cell), Paragraph("Longest shortest path across all 10,196 GCC proteins (SciPy BFS)", tbl_cell)],
        [Paragraph("Exact Avg Shortest Path (L_actual)", tbl_cell), Paragraph("4.9764 hops", tbl_cell), Paragraph("Any two core human proteins communicate in under 5 binding hops", tbl_cell)],
        [Paragraph("Clustering (C) / Triangles", tbl_cell), Paragraph("0.4692 / 467,701", tbl_cell), Paragraph("Global Transitivity = 0.4829; GCC C = 0.4852 — dense local complexes", tbl_cell)],
    ]
    story.append(styled_table(conn_rows, [165, 110, content_w - 275]))
    story.append(Spacer(1, 5))

    story.append(Paragraph("6.1 Formal Small-World Verification &amp; Hierarchical Modularity", h2))
    sw_rows = [
        [Paragraph("<b>Property</b>", tbl_hdr), Paragraph("<b>Human PPI (GCC)</b>", tbl_hdr), Paragraph("<b>Erdos-Renyi Baseline</b>", tbl_hdr), Paragraph("<b>Small-World Verdict (sigma = 257.2 &gt;&gt; 1)</b>", tbl_hdr)],
        [Paragraph("Clustering Coefficient (C)", tbl_cell), Paragraph("<b>0.4852</b> (full: 0.4692)", tbl_cell), Paragraph("0.00134  (&lt;k&gt; / N)", tbl_cell), Paragraph("<b>PASS: 362x higher clustering (351x full)!</b>", tbl_cell)],
        [Paragraph("Avg Shortest Path (L)", tbl_cell), Paragraph("<b>4.9764 hops</b>", tbl_cell), Paragraph("3.5314 hops  (ln N / ln &lt;k&gt;)", tbl_cell), Paragraph("<b>PASS: Logarithmic path length (~5 hops)</b>", tbl_cell)],
    ]
    story.append(styled_table(sw_rows, [125, 115, 125, content_w - 365]))
    story.append(Spacer(1, 5))

    story.append(scaled_image(FIG_DIR / "fig6_paths_and_clustering.png", max_w=content_w, max_h=175))
    story.append(Paragraph(
        "<b>Figure 3 (Shortest-Path Distribution &amp; Hierarchical Clustering C(k)):</b> Left — Exact hop distribution across "
        "all 103.9M ordered protein pairs in the Giant Component (mode = 5 hops, max = 16). Right — Mean local clustering decays "
        "as C(k) ~ k^(-0.42), the classic Ravasz-Barabasi signature of <b>hierarchical modularity</b>: low-degree subunits form "
        "dense cliques, while high-degree hubs bridge distinct complexes.",
        caption,
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("6.2 Special Graphs &amp; Biological Case Study (<font name='Courier'>FLRT3 — ADGRL3 — TENM2</font>)", h2))
    story.append(make_callout(
        "<b>Isolated P_3 Open Triad &amp; Cut-Vertex:</b> Among the 98 isolated 3-node components sits <b>FLRT3 — ADGRL3 — TENM2</b> "
        "(Diameter = 2, C_ADGRL3 = 0, two bridge edges, and <b>ADGRL3</b> as an articulation point). In human cortex wiring, "
        "synaptic Latrophilin-3 (ADGRL3) bridges FLRT3 and TENM2 across neurons; losing ADGRL3 severs the triad completely.",
        bg=ACCENT_BG, border=TEAL,
    ))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 6: CENTRALITY MEASURES
    # =========================================================================
    story.append(Paragraph("7. Centrality Analysis — Hubs, Bridges & Master Regulators", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "We computed complementary centrality families across all 11,442 proteins: <b>Degree</b> (and confidence-weighted "
        "<b>Strength</b>), <b>Betweenness</b> (Brandes k=500 pivots), <b>Closeness</b> (Wasserman-Faust plus <b>Harmonic "
        "Closeness</b> for disconnected modules), <b>PageRank</b> (d = 0.85), and <b>Eigenvector Centrality</b>. Notably, "
        "un-damped Eigenvector Centrality concentrates inside the dense histone nucleosome clique (H4C6 = 0.1252, H3C12 = 0.1188), "
        "whereas PageRank's damping factor (d = 0.85) prevents clique localization and surfaces cross-pathway signaling switches.",
        body,
    ))

    story.append(scaled_image(FIG_DIR / "fig2_top_centralities.png", max_w=content_w, max_h=320))
    story.append(Paragraph(
        "<b>Figure 4 (Centrality Leaders):</b> Top 10 human proteins ranked across Degree, Betweenness, Closeness, and PageRank. "
        "Notice how different centralities surface distinct biological roles: Ubiquitin/Ribosomal proteins dominate Degree, "
        "while NUDCD1, TP53, EGFR, and Alzheimer's Tau (MAPT) dominate Betweenness bridges, and TP53 sits #1 in both Closeness (0.2855) and Harmonic Closeness (0.3205).",
        caption,
    ))
    story.append(Spacer(1, 3))

    cent_rows = [
        [Paragraph("<b>Protein</b>", tbl_hdr), Paragraph("<b>Key Rank(s)</b>", tbl_hdr), Paragraph("<b>Comm.</b>", tbl_hdr), Paragraph("<b>Biological Role &amp; SNA Interpretation</b>", tbl_hdr)],
        [Paragraph("<b>TP53</b>", tbl_cell), Paragraph("#1 Closeness (0.2855)<br/>#2 Betweenness (0.0533)<br/>#5 Degree (225)", tbl_cell), Paragraph("C1", tbl_cell), Paragraph("<b>Tumor Suppressor p53 (Guardian of the Genome):</b> Geometric center of the human interactome; fastest reach to all cellular pathways.", tbl_cell)],
        [Paragraph("<b>RPS27A / UBC / UBA52</b>", tbl_cell), Paragraph("#1–#3 Degree<br/>(292, 274, 244)", tbl_cell), Paragraph("C1", tbl_cell), Paragraph("<b>Ubiquitin-Ribosomal System:</b> Universal cellular recycling tags; physically bind hundreds of proteins across nearly every process.", tbl_cell)],
        [Paragraph("<b>NUDCD1</b>", tbl_cell), Paragraph("#1 Betweenness (0.0959)<br/>#2 Closeness &amp; PageRank", tbl_cell), Paragraph("C17", tbl_cell), Paragraph("<b>Primary Pathway Bottleneck:</b> Acts as a critical cross-module bridge linking disparate clusters; strong candidate drug/disruption node.", tbl_cell)],
        [Paragraph("<b>EGFR</b>", tbl_cell), Paragraph("#3 Betweenness (0.0505)<br/>#5 PageRank / #6 Degree", tbl_cell), Paragraph("C0", tbl_cell), Paragraph("<b>Epidermal Growth Factor Receptor:</b> Master cell-growth signaling hub and primary targeted-therapy receptor in lung/colon cancers.", tbl_cell)],
        [Paragraph("<b>MAPT</b>", tbl_cell), Paragraph("#4 Betweenness (0.0425)<br/>#5 Closeness (0.2753)", tbl_cell), Paragraph("C0", tbl_cell), Paragraph("<b>Microtubule-Associated Protein Tau:</b> Critical neuronal structural bridge; misfolding causes Alzheimer's disease &amp; frontotemporal dementia.", tbl_cell)],
        [Paragraph("<b>GNB1 / GNAI1</b>", tbl_cell), Paragraph("#1 &amp; #3 PageRank<br/>(0.00217, 0.00161)", tbl_cell), Paragraph("C7", tbl_cell), Paragraph("<b>G-Protein Signal Subunits:</b> Prestigious signal-transduction switches linked to hundreds of high-value membrane receptors.", tbl_cell)],
    ]
    story.append(styled_table(cent_rows, [75, 112, 46, content_w - 233]))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 7: COMMUNITY DETECTION & MODULARITY
    # =========================================================================
    story.append(Paragraph("8. Community Detection (Louvain) & Modularity Analysis", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "While connected components separate small isolated complexes from the 10,196-node Giant Component, uncovering "
        "functional biological departments <i>inside</i> the Giant Component requires community detection. Applying the "
        "<b>Louvain Modularity Optimization Algorithm</b> (<font name='Courier'>seed=42</font>) partitioned the network "
        "into <b>495 distinct communities</b> with an exceptionally high modularity score of <b>Q = 0.8146</b>.",
        body,
    ))
    story.append(make_callout(
        "<b>Modularity Quality Benchmark (Q = 0.8146):</b> In network science (Newman &amp; Girvan), real-world networks with "
        "meaningful community structure typically exhibit Q between 0.30 and 0.70. Achieving <b>Q = 0.8146</b> proves that "
        "physical interactions inside human cells are overwhelmingly modular—proteins interact densely inside specialized "
        "molecular machines and sparsely across distinct biological systems."
    ))
    story.append(Spacer(1, 8))

    story.append(scaled_image(FIG_DIR / "fig3_community_sizes.png", max_w=content_w, max_h=220))
    story.append(Paragraph(
        "<b>Figure 5 (Louvain Community Size Distribution):</b> Protein counts across the 15 largest Louvain communities "
        "(C0 through C14), ordered by size. Together, the top 15 communities capture 6,795 proteins (59.4% of the entire "
        "human physical interactome), while the remaining tail captures smaller specialized complexes.",
        caption,
    ))
    story.append(Spacer(1, 4))

    story.append(Paragraph("8.1 Top 5 Largest Biological Communities (Topology + Objective Annotation Enrichment)", h2))
    comm_rows = [
        [Paragraph("<b>ID</b>", tbl_hdr), Paragraph("<b>Size</b>", tbl_hdr), Paragraph("<b>Top Hub Proteins</b>", tbl_hdr), Paragraph("<b>Pathway &amp; Enriched Terms (Data-Driven c-TF-IDF)</b>", tbl_hdr)],
        [Paragraph("<b>C0</b>", tbl_cell), Paragraph("1,068", tbl_cell), Paragraph("EGFR, GRB2, MAPT, COPS5, DYNLL1", tbl_cell), Paragraph("<b>Growth-Factor Signaling:</b> <i>signaling, kinase, receptor, activation, growth, proliferation</i>.", tbl_cell)],
        [Paragraph("<b>C1</b>", tbl_cell), Paragraph("771", tbl_cell), Paragraph("RPS27A, UBC, UBA52, TP53, H4C6", tbl_cell), Paragraph("<b>Chromatin, DNA Repair &amp; Ubiquitin:</b> <i>histone, repair, replication, chromatin, ubiquitin, damage</i>.", tbl_cell)],
        [Paragraph("<b>C2</b>", tbl_cell), Paragraph("634", tbl_cell), Paragraph("TRAF6, TRAF2, SQSTM1, BIRC2, BTRC", tbl_cell), Paragraph("<b>Innate Immunity &amp; Apoptosis:</b> <i>nf-kappa-b, activation, apoptosis, mitochondrial, innate</i>.", tbl_cell)],
        [Paragraph("<b>C3</b>", tbl_cell), Paragraph("554", tbl_cell), Paragraph("HDAC1, ACTB, ACTG1, RBBP4, HDAC2", tbl_cell), Paragraph("<b>Epigenetic Silencing &amp; Actin:</b> <i>transcriptional, transcription, histone, chromatin, actin</i>.", tbl_cell)],
        [Paragraph("<b>C4</b>", tbl_cell), Paragraph("501", tbl_cell), Paragraph("DCTN1, AP2B1, CAPZB, RAB7A, AP2M1", tbl_cell), Paragraph("<b>Vesicle &amp; Endosomal Trafficking:</b> <i>trafficking, vesicles, transport, membrane, sorting, endosomal</i>.", tbl_cell)],
    ]
    story.append(styled_table(comm_rows, [32, 42, 165, content_w - 239]))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 8: CYTOSCAPE VISUALIZATION & BIOLOGICAL MACHINE IDENTIFICATION
    # =========================================================================
    story.append(Paragraph("9. Cytoscape Core Interactome Visualization", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "Rendering all 70,797 edges simultaneously in a 2D GUI creates an unreadable visual hairball. Following network "
        "visualization best practices, all mathematical metrics were computed on the full 11,442-node graph, and we "
        "exported the <b>Top-300 Core Hub Subnetwork</b> (<font name='Courier'>top300_core_ppi.graphml</font>, 300 nodes, "
        "6,896 edges) into <b>Cytoscape</b> with embedded Louvain <font name='Courier'>community_id</font> and "
        "<font name='Courier'>degree</font> attributes. Styling used Prefuse Force-Directed Layout, Discrete Rainbow color "
        "mapping by community, Continuous node sizing by degree, and 60/255 edge transparency.",
        body,
    ))
    story.append(Spacer(1, 4))

    story.append(scaled_image(cyto_cropped, max_w=content_w, max_h=345))
    story.append(Paragraph(
        "<b>Figure 6 (Cytoscape Visualization — Top 300 Core Hubs):</b> Force-directed layout of the human core physical "
        "interactome colored by Louvain Community ID (Q = 0.8146) and sized by node degree. Purely from graph topology, "
        "distinct cellular molecular machines spontaneously separate into tightly bound color clusters.",
        caption,
    ))
    story.append(Spacer(1, 4))

    story.append(Paragraph("9.1 Visual Identification of Seven Human Cellular Machines", h2))
    vis_rows = [
        [Paragraph("<b>Cluster Color &amp; Location</b>", tbl_hdr), Paragraph("<b>Visible Landmark Proteins</b>", tbl_hdr), Paragraph("<b>Biological Molecular Machine</b>", tbl_hdr)],
        [Paragraph("<b>Orange</b> (Top Center)", tbl_cell), Paragraph("H2A/H2B/H3/H4, UBC, RPS27A, PCNA", tbl_cell), Paragraph("<b>Chromatin, Histone Nucleosome &amp; Ubiquitin Core</b>", tbl_cell)],
        [Paragraph("<b>Mint-Teal</b> (Middle Right)", tbl_cell), Paragraph("RPL9, RPL15, RPS6, RPL22, RPL27, NPM1", tbl_cell), Paragraph("<b>Cytosolic Ribosome</b> (cell's protein synthesis factory)", tbl_cell)],
        [Paragraph("<b>Purple</b> (Upper Right Island)", tbl_cell), Paragraph("MRPS30, MRPL42, MRPL52, NDUFAB1, NDUFA13", tbl_cell), Paragraph("<b>Mitochondrial Ribosome &amp; Respiratory Chain</b>", tbl_cell)],
        [Paragraph("<b>Lime-Green</b> (Bottom)", tbl_cell), Paragraph("SF3B1, SF3B3, SNRNP200, PRPF31, SNIP1", tbl_cell), Paragraph("<b>The Spliceosome</b> (pre-mRNA splicing machinery)", tbl_cell)],
        [Paragraph("<b>Red-Orange</b> (Mid-Left)", tbl_cell), Paragraph("EGFR, GRB2, MAPT, PIK3R1, CBL, COPS5", tbl_cell), Paragraph("<b>Cancer Growth-Factor Signaling &amp; Tau Pathway</b>", tbl_cell)],
        [Paragraph("<b>Bright-Green</b> (Lower-Left)", tbl_cell), Paragraph("CCT2–CCT7, TCP1, HSP90AB1, PPP2CA", tbl_cell), Paragraph("<b>TRiC/CCT Chaperonin Complex</b> (3D protein folding)", tbl_cell)],
        [Paragraph("<b>Blue</b> (Central Core)", tbl_cell), Paragraph("POLR2A, POLR2E, TAF4–TAF9, GTF2B, MED1", tbl_cell), Paragraph("<b>RNA Polymerase II Transcription Initiation Complex</b>", tbl_cell)],
    ]
    story.append(styled_table(vis_rows, [120, 175, content_w - 295]))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 9: PART B DATA SPLIT & ZERO-LEAKAGE HANDOFF CONTRACT
    # =========================================================================
    story.append(Paragraph("10. Part B Data Split &amp; Zero-Leakage Handoff Contract", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "To satisfy Project Rule <b>B4</b> (<i>remove test edges before computing network features to prevent data leakage</i>) "
        "and prevent train/test distribution shift, <font name='Courier'>prepare_part_b_split.py</font> constructs a strict "
        "<b>Spanning-Tree + 3-Way Edge Partition</b> on the Giant Connected Component (<b>10,196 proteins, 69,580 edges</b>): "
        "(1) a random Kruskal spanning tree (<b>10,195 edges</b>) is anchored in the message-passing feature graph "
        "<b>G_feat</b> (<b>41,748 total edges, 60%</b>) so G_feat stays 100% connected with zero isolated proteins; "
        "(2) <b>13,916 true edges (20%)</b> form <b>Train Positives</b> and <b>13,916 true edges (20%)</b> form <b>Test Positives</b>, "
        "both completely absent from G_feat; and (3) disjoint 1:1 <b>Negatives</b> are sampled exclusively from pairs absent "
        "from the raw STRING physical file at <i>any</i> confidence score (&gt;= 150). Every SNA feature is computed strictly on G_feat.",
        body,
    ))

    files_rows = [
        [Paragraph("<b>Exported File</b>", tbl_hdr), Paragraph("<b>Rows / Size</b>", tbl_hdr), Paragraph("<b>Role in Part A / Part B</b>", tbl_hdr)],
        [Paragraph("<font name='Courier'>output/part_a_node_metrics.csv</font>", tbl_cell), Paragraph("11,442 x 17", tbl_cell), Paragraph("Full-graph Part A node table (for Part A exploration &amp; Cytoscape; <b>do not use for link prediction</b>).", tbl_cell)],
        [Paragraph("<font name='Courier'>data/part_b/feature_graph_edges.csv</font>", tbl_cell), Paragraph("41,748 edges", tbl_cell), Paragraph("Connected message-passing subgraph <b>G_feat</b> (10,196 nodes, Diameter=18, Louvain Q=0.8212 across 55 modules).", tbl_cell)],
        [Paragraph("<font name='Courier'>data/part_b/node_features_feature_graph.csv</font>", tbl_cell), Paragraph("10,196 x 13", tbl_cell), Paragraph("Leakage-free node centralities, clustering, k-core &amp; community IDs computed strictly on G_feat.", tbl_cell)],
        [Paragraph("<font name='Courier'>data/part_b/train_pairs.csv</font>", tbl_cell), Paragraph("27,832 x 28", tbl_cell), Paragraph("Balanced 1:1 training pairs (+13,916 / -13,916) with all <b>6 Before-SNA</b> and <b>24 After-SNA</b> features.", tbl_cell)],
        [Paragraph("<font name='Courier'>data/part_b/test_pairs.csv</font>", tbl_cell), Paragraph("27,832 x 28", tbl_cell), Paragraph("Balanced 1:1 held-out test pairs (+13,916 / -13,916) scored strictly using G_feat.", tbl_cell)],
        [Paragraph("<font name='Courier'>data/part_b/split_manifest.json</font>", tbl_cell), Paragraph("JSON contract", tbl_cell), Paragraph("Exact feature column lists, random seed (42), uniform &amp; 2-hop hard-negative means, and 9 leakage checks.", tbl_cell)],
    ]
    story.append(styled_table(files_rows, [172, 76, content_w - 248]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("10.1 Self-Contained Pair Feature Matrix Schema (Before SNA vs. After SNA — Rule B2)", h2))
    schema_rows = [
        [Paragraph("<b>Feature Group</b>", tbl_hdr), Paragraph("<b>Set</b>", tbl_hdr), Paragraph("<b>Cnt</b>", tbl_hdr), Paragraph("<b>Exact Column Names in <font name='Courier'>train_pairs.csv</font> / <font name='Courier'>test_pairs.csv</font></b>", tbl_hdr)],
        [Paragraph("<b>Pair Metadata &amp; Label</b>", tbl_cell), Paragraph("ID / Target", tbl_cell), Paragraph("4", tbl_cell), Paragraph("<font name='Courier'>u, v</font> (canonical HGNC symbols), <font name='Courier'>label</font> (1 = physical PPI, 0 = non-interacting), <font name='Courier'>split</font>.", tbl_cell)],
        [Paragraph("<b>Sequence Length Attributes</b>", tbl_cell), Paragraph("<b>Before SNA</b>", tbl_cell), Paragraph("4", tbl_cell), Paragraph("<font name='Courier'>protein_size_u, protein_size_v, size_diff</font> (|s_u - s_v|), <font name='Courier'>size_ratio</font> (min/max in (0,1]).", tbl_cell)],
        [Paragraph("<b>Functional Text Similarity</b>", tbl_cell), Paragraph("<b>Before SNA</b>", tbl_cell), Paragraph("2", tbl_cell), Paragraph("<font name='Courier'>annot_tfidf_cosine</font> (L2 TF-IDF cosine of STRING annotations), <font name='Courier'>shared_keywords</font> (28 bio stems).", tbl_cell)],
        [Paragraph("<b>2-Hop &amp; 3-Hop Topology</b>", tbl_cell), Paragraph("<b>After SNA</b>", tbl_cell), Paragraph("7", tbl_cell), Paragraph("<font name='Courier'>common_neighbors, jaccard, adamic_adar, resource_allocation, preferential_attachment, l3_score, shortest_path_dist</font> (all on G_feat).", tbl_cell)],
        [Paragraph("<b>Pairwise Centrality Aggs</b>", tbl_cell), Paragraph("<b>After SNA</b>", tbl_cell), Paragraph("10", tbl_cell), Paragraph("Symmetric <font name='Courier'>*_sum</font> &amp; <font name='Courier'>*_diff</font> on G_feat for <font name='Courier'>degree, betweenness, closeness, pagerank, clustering</font>.", tbl_cell)],
        [Paragraph("<b>Modular Co-Membership</b>", tbl_cell), Paragraph("<b>After SNA</b>", tbl_cell), Paragraph("1", tbl_cell), Paragraph("<font name='Courier'>same_community</font> (1 if Louvain on G_feat assigns u and v to the same module, else 0).", tbl_cell)],
    ]
    story.append(styled_table(schema_rows, [118, 62, 28, content_w - 208]))

    story.append(PageBreak())

    # =========================================================================
    # PAGE 10: EMPIRICAL SPLIT VERIFICATION, L3 INSIGHT & CONCLUSIONS
    # =========================================================================
    story.append(Paragraph("10.2 Empirical Feature Separation on Held-Out Test Splits (Zero Leakage Verified)", h2))
    story.append(Paragraph(
        "Table below reports the measured class means on <b><font name='Courier'>test_pairs.csv</font></b> (uniform negatives) "
        "alongside 2-hop hard negatives (distance-2 pairs sharing &gt;= 1 neighbor in G_feat, exportable via <font name='Courier'>--include-hard</font>). "
        "Notice two critical findings ready for Part B6: (1) SNA features separate true interactions dramatically better than "
        "non-network attributes alone, and (2) on distance-2 hard negatives, <b>Kovacs' 3-hop <font name='Courier'>l3_score</font> "
        "achieves a 13.1x positive-to-negative ratio</b> (5.449 vs. 0.415) whereas <b><font name='Courier'>jaccard</font> drops to "
        "1.45x</b> (0.189 vs. 0.130), directly confirming complementary 3D binding interfaces in physical PPIs.",
        body,
    ))

    te_u = split["pair_feature_means_by_label"]["test"]
    te_h = split["pair_feature_means_by_label"]["test_hard"]
    sep_rows = [
        [Paragraph("<b>Feature (on G_feat)</b>", tbl_hdr), Paragraph("<b>Set</b>", tbl_hdr), Paragraph("<b>Test Neg (y=0)</b>", tbl_hdr), Paragraph("<b>Hard Neg (d=2)</b>", tbl_hdr), Paragraph("<b>Test Pos (y=1)</b>", tbl_hdr)],
        [Paragraph("<font name='Courier'>annot_tfidf_cosine</font>", tbl_cell), Paragraph("Before SNA", tbl_cell), Paragraph(f"{te_u['annot_tfidf_cosine']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['annot_tfidf_cosine']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['annot_tfidf_cosine']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>shared_keywords</font>", tbl_cell), Paragraph("Before SNA", tbl_cell), Paragraph(f"{te_u['shared_keywords']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['shared_keywords']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['shared_keywords']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>common_neighbors</font>", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['common_neighbors']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['common_neighbors']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['common_neighbors']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>jaccard</font>", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['jaccard']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['jaccard']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['jaccard']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>adamic_adar</font>", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['adamic_adar']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['adamic_adar']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['adamic_adar']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>l3_score</font> (3-hop paths)", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['l3_score']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['l3_score']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['l3_score']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>preferential_attachment</font>", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['preferential_attachment']['0']:.1f}", tbl_cell), Paragraph(f"{te_h['preferential_attachment']['0']:.1f}", tbl_cell), Paragraph(f"<b>{te_u['preferential_attachment']['1']:.1f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>shortest_path_dist</font>", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['shortest_path_dist']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['shortest_path_dist']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['shortest_path_dist']['1']:.4f}</b>", tbl_cell)],
        [Paragraph("<font name='Courier'>same_community</font>", tbl_cell), Paragraph("After SNA", tbl_cell), Paragraph(f"{te_u['same_community']['0']:.4f}", tbl_cell), Paragraph(f"{te_h['same_community']['0']:.4f}", tbl_cell), Paragraph(f"<b>{te_u['same_community']['1']:.4f}</b>", tbl_cell)],
    ]
    story.append(styled_table(sep_rows, [145, 72, 95, 99, 100]))
    story.append(Spacer(1, 7))

    story.append(make_callout(
        "<b>Nine Automated Zero-Leakage &amp; Integrity Assertions Verified (<font name='Courier'>split_manifest.json</font>):</b><br/>"
        "&#10003; <font name='Courier'>E(G_feat) &#8745; E(train_pos) = &#8709;</font> and <font name='Courier'>E(G_feat) &#8745; E(test_pos) = &#8709;</font> (neither train nor test target edges exist in G_feat).<br/>"
        "&#10003; <font name='Courier'>train_pos &#8745; test_pos = &#8709;</font> and <font name='Courier'>train_neg &#8745; test_neg = &#8709;</font>; exact partition <font name='Courier'>41,748 + 13,916 + 13,916 = 69,580</font> LCC edges.<br/>"
        "&#10003; Zero negatives appear anywhere in raw STRING v12.5 (<font name='Courier'>combined_score &gt;= 150</font>, 648,245 total physical pairs).<br/>"
        "&#10003; <font name='Courier'>G_feat</font> is 100% connected (<font name='Courier'>min_degree &gt;= 1</font>), and all 24 feature columns contain zero NaN / Inf entries.",
        bg=WARN_BG, border=WARN_BORDER,
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph("11. Part A Summary &amp; Key Conclusions", h1))
    story.append(HRFlowable(width="100%", thickness=0.7, color=TEAL, spaceAfter=5))
    story.append(Paragraph(
        "1. <b>Scale-Free, Assortative &amp; Hierarchical Small-World Topology:</b> The Human Physical Interactome "
        "(11,442 proteins, 70,797 links) exhibits heavy-tailed scale-free scaling (log-log gamma = 2.04, R² = 0.915; "
        "KS-tail MLE gamma = 3.49), 351x random clustering (C = 0.4692, 467,701 triangles, Watts-Strogatz sigma = 257.2), "
        "short paths (L = 4.98 hops, Diameter = 16), positive assortativity (r = +0.293), and hierarchical C(k) ~ k^(-0.42).",
        bullet,
    ))
    story.append(Paragraph(
        "2. <b>Centrality Surfaces Master Disease Regulators:</b> Pure graph topology elevates clinically pivotal proteins—"
        "placing tumor suppressor <b>TP53</b> at #1 in Closeness &amp; Harmonic Closeness, Ubiquitin tags (<b>RPS27A, UBC</b>) "
        "at #1–#2 in Degree, G-protein switches (<b>GNB1</b>) at #1 in PageRank, and cancer/Alzheimer's bridges "
        "(<b>NUDCD1, EGFR, MAPT</b>) at the top of Betweenness Centrality.",
        bullet,
    ))
    story.append(Paragraph(
        "3. <b>Modularity &amp; Turnkey Part B Readiness:</b> Louvain clustering achieved <b>Q = 0.8146</b> across 495 modules "
        "(confirmed objectively by c-TF-IDF annotation enrichment and Cytoscape visualization), and our leakage-free "
        "Part B split (<font name='Courier'>data/part_b/</font>) delivers 55,664 labeled protein pairs with 6 Before-SNA and "
        "24 After-SNA features ready for immediate Logistic Regression vs. Tree-Ensemble benchmarking.",
        bullet,
    ))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated: {OUT_PDF}")


if __name__ == "__main__":
    build_report()
