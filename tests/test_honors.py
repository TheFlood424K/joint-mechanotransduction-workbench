"""Offline unit tests for the honors package (no network access)."""

from __future__ import annotations

import gzip
from pathlib import Path

import httpx
import pytest

from mechanotransduction_workbench.honors import pathways
from mechanotransduction_workbench.honors.checklist import contract_checklist
from mechanotransduction_workbench.honors.geo import (
    COUNTS_DATASETS,
    COUNTS_GENE_ALIASES,
    DATASETS,
    GROUP_RULES_BY_ACCESSION,
    GSE36700_GROUP_RULES,
    GSE48780_GROUP_RULES,
    GSE55457_GROUP_RULES,
    GSE55584_GROUP_RULES,
    GSE77298_GROUP_RULES,
    GSE82107_GROUP_RULES,
    GSE206848_GROUP_RULES,
    MECHANOTRANSDUCTION_GENES,
    PANEL_GENES,
    PANEL_PROBES,
    assign_groups,
    counts_matrix_url,
    cytokine_table,
    cytokine_table_from_counts,
    group_rules_for_accession,
    panel_table,
    panel_table_from_counts,
    parse_series_matrix,
    platform_annot_url,
    probe_map,
    series_matrix_url,
)
from mechanotransduction_workbench.honors.prisma import (
    PrismaStore,
    ScreeningRecord,
    SearchRecord,
    load_seed,
)
from mechanotransduction_workbench.honors.scaffold import paper_scaffold, scaffold_markdown
from mechanotransduction_workbench.honors.sources import (
    Source,
    SourceStore,
    apa_reference,
    load_seed_sources,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MATRIX_TEXT = """\
!Sample_title\t"Healthy sample 1"\t"Healthy sample 2"\t"RA sample 1"\t"RA sample 2"
!Sample_geo_accession\t"GSM1"\t"GSM2"\t"GSM3"\t"GSM4"
!Sample_source_name_ch1\t"synovial tissue"\t"synovial tissue"\t"synovial tissue"\t"synovial tissue"
!Sample_characteristics_ch1\t"disease state: healthy control"\t"disease state: healthy control"\t"disease state: rheumatoid arthritis"\t"disease state: rheumatoid arthritis"
!series_matrix_table_begin
"ID_REF"\t"GSM1"\t"GSM2"\t"GSM3"\t"GSM4"
"p1"\t7\t15\t3\t3
"p2"\t1\t1\t31\t31
!series_matrix_table_end
"""

ANNOT_TEXT = """\
#ID = ID from Platform data table
#Gene symbol = Entrez Gene symbol
!platform_table_begin
ID\tGene title\tGene symbol\tGene ID
p1\tgene one\tGENE1\t111
p2\tgene two\tGENE2\t222
p3\tother gene\tOTHER\t333
!platform_table_end
"""

GROUP_RULES = {"Healthy": ["healthy"], "RA": ["rheumatoid"]}


@pytest.fixture()
def matrix_path(tmp_path: Path) -> Path:
    path = tmp_path / "mini_series_matrix.txt.gz"
    with gzip.open(path, "wt") as fh:
        fh.write(MATRIX_TEXT)
    return path


@pytest.fixture()
def annot_path(tmp_path: Path) -> Path:
    path = tmp_path / "mini.annot.gz"
    with gzip.open(path, "wt") as fh:
        fh.write(ANNOT_TEXT)
    return path


# ---------------------------------------------------------------------------
# PRISMA
# ---------------------------------------------------------------------------


def _record(rid: str, screening: str, fulltext: str = "not_assessed", reason=None):
    return ScreeningRecord(
        record_id=rid,
        title=f"Record {rid}",
        screening_decision=screening,
        fulltext_decision=fulltext,
        exclusion_reason=reason,
    )


def test_prisma_flow_math(tmp_path: Path):
    store = PrismaStore(tmp_path / "prisma.json")
    store.add_search(SearchRecord(database="PubMed", query="q1", date_run="2026-11-30", hits=100))
    store.add_search(SearchRecord(database="Scopus", query="q2", date_run="2026-11-30", hits=50))
    for i in range(3):
        store.add_record(_record(f"dup{i}", "duplicate"))
    for i in range(10):
        store.add_record(_record(f"ex{i}", "exclude"))
    store.add_record(_record("in1", "include", "include"))
    store.add_record(_record("in2", "include", "include"))
    store.add_record(_record("fx1", "include", "exclude", "Wrong population"))
    store.add_record(_record("fx2", "include", "exclude", "Wrong population"))
    store.add_record(_record("pend", "include"))

    counts = store.flow_counts()
    assert counts["identified"] == 150
    assert counts["duplicates_removed"] == 3
    assert counts["records_screened"] == 15
    assert counts["records_excluded_screening"] == 10
    assert counts["reports_sought"] == 5
    assert counts["reports_assessed"] == 4
    assert counts["reports_not_retrieved"] == 1
    assert counts["reports_excluded_fulltext"] == 2
    assert counts["exclusion_reasons"] == {"Wrong population": 2}
    assert counts["studies_included"] == 2

    data = store.flow_diagram_data()
    assert data["counts"] == counts
    assert data["boxes"][-1]["count"] == 2
    assert "Studies included in review: 2" in store.render_flow_text()
    assert "<svg" in store.render_flow_svg()


def test_prisma_seed_loads_real_searches(tmp_path: Path):
    store = PrismaStore(tmp_path / "prisma.json")
    loaded = load_seed(store)
    assert loaded == 4
    assert len(store.searches) == 4
    assert store.flow_counts()["identified"] == 1797 + 86 + 274
    scopus = [s for s in store.searches if s.database == "Scopus"]
    assert scopus and scopus[0].hits is None
    # Idempotent
    assert load_seed(store) == 0


def test_prisma_store_roundtrip(tmp_path: Path):
    path = tmp_path / "prisma.json"
    store = PrismaStore(path)
    store.add_search(SearchRecord(database="PubMed", query="q", date_run="2026-11-30", hits=7))
    store.add_record(_record("r1", "include", "include"))
    store.save()
    reloaded = PrismaStore(path)
    assert len(reloaded.searches) == 1
    assert reloaded.flow_counts()["studies_included"] == 1


# ---------------------------------------------------------------------------
# GEO
# ---------------------------------------------------------------------------


def test_geo_url_builders():
    assert series_matrix_url("GSE55235").endswith(
        "series/GSE55nnn/GSE55235/matrix/GSE55235_series_matrix.txt.gz"
    )
    assert "platforms/GPLnnn/GPL96/annot/GPL96.annot.gz" in platform_annot_url("GPL96")


def test_parse_series_matrix(matrix_path: Path):
    expression, metadata = parse_series_matrix(matrix_path)
    assert expression.shape == (2, 4)
    assert expression.loc["p1", "GSM1"] == 7.0
    assert metadata.loc["GSM3", "title"] == "RA sample 1"
    groups = assign_groups(metadata, GROUP_RULES)
    assert groups["GSM1"] == "Healthy"
    assert groups["GSM4"] == "RA"


def test_probe_map(annot_path: Path):
    mapping = probe_map(annot_path, ["GENE1", "GENE2", "MISSING"])
    assert mapping == {"GENE1": ["p1"], "GENE2": ["p2"], "MISSING": []}


def test_cytokine_table_hand_computed(matrix_path: Path, annot_path: Path):
    df = cytokine_table(matrix_path, annot_path, genes=["GENE1", "GENE2"], group_rules=GROUP_RULES)
    probe_rows = df[df["level"] == "probe"].set_index("probe")
    # log2(x+1): GENE1 Healthy mean of log2(8), log2(16) = (3+4)/2 = 3.5
    assert probe_rows.loc["p1", "mean_Healthy"] == pytest.approx(3.5)
    # RA: log2(4), log2(4) = 2.0
    assert probe_rows.loc["p1", "mean_RA"] == pytest.approx(2.0)
    assert probe_rows.loc["p1", "log2fc_RA_vs_Healthy"] == pytest.approx(-1.5)
    # GENE2: Healthy log2(2)=1; RA log2(32)=5
    assert probe_rows.loc["p2", "mean_Healthy"] == pytest.approx(1.0)
    assert probe_rows.loc["p2", "mean_RA"] == pytest.approx(5.0)
    assert probe_rows.loc["p2", "log2fc_RA_vs_Healthy"] == pytest.approx(4.0)
    # Single-probe genes: gene row equals probe row
    gene_rows = df[df["level"] == "gene"].set_index("gene")
    assert gene_rows.loc["GENE1", "mean_Healthy"] == pytest.approx(3.5)


def test_geo_group_rules_registry():
    assert set(GROUP_RULES_BY_ACCESSION) == {
        "GSE55235",
        "GSE55457",
        "GSE77298",
        "GSE1919",
        "GSE12021",
        "GSE48780",
        "GSE206848",
        "GSE36700",
        "GSE55584",
        "GSE82107",
    }
    assert set(DATASETS) == set(GROUP_RULES_BY_ACCESSION)
    assert group_rules_for_accession("GSE77298") is GSE77298_GROUP_RULES
    assert group_rules_for_accession("GSE55457") is GSE55457_GROUP_RULES
    assert group_rules_for_accession("GSE48780") is GSE48780_GROUP_RULES
    assert group_rules_for_accession("GSE206848") is GSE206848_GROUP_RULES
    assert group_rules_for_accession("GSE36700") is GSE36700_GROUP_RULES
    assert group_rules_for_accession("GSE55584") is GSE55584_GROUP_RULES
    assert group_rules_for_accession("GSE82107") is GSE82107_GROUP_RULES
    # GSE89408 (RNA-seq) has no series-matrix group rules; it is wired
    # through its supplementary count matrix instead (COUNTS_DATASETS).
    with pytest.raises(ValueError, match="GSE89408"):
        group_rules_for_accession("GSE89408")
    assert set(COUNTS_DATASETS) == {"GSE89408"}
    assert COUNTS_DATASETS["GSE89408"]["samples"] == {"Healthy": 28, "OA": 22, "RA": 152}


def test_geo_gse48780_ra_only_assignment():
    import pandas as pd

    # Metadata shaped like the real GSE48780 series: every sample is an
    # RA patient, so every sample lands in the single RA group.
    metadata = pd.DataFrame.from_dict(
        {
            "GSM1": {
                "title": "Rheumatoid Arthritis HF-27123",
                "source": "Rheumatoid Arthritis patient",
                "characteristics": "",
            },
            "GSM2": {
                "title": "Rheumatoid Arthritis HF-21469",
                "source": "Rheumatoid Arthritis patient",
                "characteristics": "",
            },
        },
        orient="index",
    )
    groups = assign_groups(metadata, GSE48780_GROUP_RULES)
    assert list(groups) == ["RA", "RA"]
    # The registry documents the RA-only limitation.
    assert DATASETS["GSE48780"]["samples"] == {"RA": 83}
    assert "RA-only" in DATASETS["GSE48780"]["note"]


def test_geo_cytokine_table_from_counts(tmp_path: Path):
    counts_text = (
        "gene\tnormal_tissue_1\tnormal_tissue_2\tOA_tissue_1\tRA_tissue_1\tRA_tissue_2\tAG_tissue_1\n"
        "IL1B\t7\t15\t3\t31\t31\t999\n"
        "IL6\t1\t1\t7\t3\t3\t999\n"
        "TNF\t0\t0\t1\t1\t1\t999\n"
    )
    counts_path = tmp_path / "counts.txt"
    counts_path.write_text(counts_text)
    df = cytokine_table_from_counts(counts_path)
    rows = df.set_index("gene")
    # log2(x+1): IL1B Healthy = mean(log2 8, log2 16) = 3.5; RA = log2 32 = 5
    assert rows.loc["IL1B", "mean_Healthy"] == pytest.approx(3.5)
    assert rows.loc["IL1B", "mean_RA"] == pytest.approx(5.0)
    assert rows.loc["IL1B", "log2fc_RA_vs_Healthy"] == pytest.approx(1.5)
    assert rows.loc["IL6", "mean_OA"] == pytest.approx(3.0)
    # The arthralgia column (AG_tissue) matches no prefix and is ignored.
    assert "mean_AG" not in df.columns
    with pytest.raises(ValueError, match="NFKB1"):
        cytokine_table_from_counts(counts_path, genes=["NFKB1"])


def test_geo_new_dataset_group_assignment():
    import pandas as pd

    # Metadata shaped like the real GSE55457 series: controls are called
    # "normal", and the OA source name carries the series' own
    # "osteoarthrisits" misspelling while characteristics are spelled right.
    metadata = pd.DataFrame.from_dict(
        {
            "GSM1": {
                "title": "Normal, synovial membrane patient EB_125 (U133A)",
                "source": "synovial membrane patient EB_125 (normal controls)",
                "characteristics": "clinical status: normal control",
            },
            "GSM2": {
                "title": "Osteoarthritis, synovial membrane patient EB_21 (U133A)",
                "source": "synovial membrane patient EB_21 (osteoarthrisits)",
                "characteristics": "clinical status: osteoarthritis",
            },
            "GSM3": {
                "title": "Rheumatoid arthritis, synovial membrane patient EB_20 (U133A)",
                "source": "synovial membrane patient EB_20 (rheumatoid arthritis)",
                "characteristics": "clinical status: rheumatoid arthritis",
            },
        },
        orient="index",
    )
    groups = assign_groups(metadata, GSE55457_GROUP_RULES)
    assert groups["GSM1"] == "Healthy"
    assert groups["GSM2"] == "OA"
    assert groups["GSM3"] == "RA"


def test_geo_gse77298_rules_on_fixture(matrix_path: Path, annot_path: Path):
    # The mini fixture's characteristics ("healthy control" /
    # "rheumatoid arthritis") match the GSE77298 rule patterns.
    expression, metadata = parse_series_matrix(matrix_path)
    groups = assign_groups(metadata, GSE77298_GROUP_RULES)
    assert groups["GSM1"] == "Healthy"
    assert groups["GSM3"] == "RA"


def test_geo_gse206848_group_assignment():
    import pandas as pd

    # Metadata shaped like the real GSE206848 series: the group is
    # named in the "tissue:" characteristic (autopsy normals, late
    # stage OA / RA from knee replacement).
    metadata = pd.DataFrame.from_dict(
        {
            "GSM1": {
                "title": "NS1",
                "source": "KNEE Synovium",
                "characteristics": "tissue: Normal synovium procured at autopsy",
            },
            "GSM2": {
                "title": "OAS1",
                "source": "KNEE Synovium",
                "characteristics": (
                    "tissue: Late stage OA - synovium procured during "
                    "knee replacement surgery"
                ),
            },
            "GSM3": {
                "title": "RAS5",
                "source": "KNEE Synovium",
                "characteristics": (
                    "tissue: Late stage RA - synovium procured during "
                    "knee replacement surgery"
                ),
            },
        },
        orient="index",
    )
    groups = assign_groups(metadata, GSE206848_GROUP_RULES)
    assert groups["GSM1"] == "Healthy"
    assert groups["GSM2"] == "OA"
    assert groups["GSM3"] == "RA"
    # The registry documents the small RA arm.
    assert DATASETS["GSE206848"]["samples"] == {"Healthy": 7, "OA": 7, "RA": 2}
    assert "n = 2" in DATASETS["GSE206848"]["note"]


def test_geo_gse36700_group_assignment():
    import pandas as pd

    # Metadata shaped like the real GSE36700 series: disease named in
    # the source and the "disease:" characteristic. The SLE biopsy
    # matches no pattern and stays unassigned.
    metadata = pd.DataFrame.from_dict(
        {
            "GSM1": {
                "title": "OA1",
                "source": (
                    "Synovial biopsies (n = 4 to 6), obtained by needle "
                    "arthroscopy from the swollen knee of a patient with "
                    "osteoarthritis"
                ),
                "characteristics": (
                    "tissue: synovial biopsies; disease: Osteoarthritis; "
                    "age: 71; gender: f; treatment: NSAIDs"
                ),
            },
            "GSM2": {
                "title": "RA1",
                "source": (
                    "Synovial biopsies (n = 4 to 6), obtained by needle "
                    "arthroscopy from the swollen knee of a patient with "
                    "rheumatoid arthritis"
                ),
                "characteristics": (
                    "tissue: synovial biopsies; disease: Rheumatoid "
                    "arthritis; age: 52; gender: m; treatment: NSAIDs"
                ),
            },
            "GSM3": {
                "title": "SLE1",
                "source": (
                    "Synovial biopsies (n = 4 to 6), obtained by needle "
                    "arthroscopy from the swollen knee of a patient with "
                    "lupus arthritis"
                ),
                "characteristics": (
                    "tissue: synovial biopsies; disease: Systemic lupus "
                    "erythematosus; age: 38; gender: f; treatment: -"
                ),
            },
        },
        orient="index",
    )
    groups = assign_groups(metadata, GSE36700_GROUP_RULES)
    assert groups["GSM1"] == "OA"
    assert groups["GSM2"] == "RA"
    assert pd.isna(groups["GSM3"])  # unassigned: matches no group pattern
    assert DATASETS["GSE36700"]["samples"] == {"OA": 5, "RA": 7}


def test_geo_gse55584_group_assignment():
    import pandas as pd

    # Metadata shaped like the real GSE55584 series: disease named in
    # title, source and "clinical status" characteristic.
    metadata = pd.DataFrame.from_dict(
        {
            "GSM1": {
                "title": "Rheumatoid arthritis, synovial membrane patient K36 (U133A)",
                "source": "synovial membrane patient K36 (rheumatoid arthritis)",
                "characteristics": (
                    "gender: male; age: 52; clinical status: rheumatoid arthritis"
                ),
            },
            "GSM2": {
                "title": "Osteoarthritis, synovial membrane patient R41 (U133A)",
                "source": "synovial membrane patient R41 (osteoarthritis)",
                "characteristics": (
                    "gender: female; age: 71; clinical status: osteoarthritis"
                ),
            },
        },
        orient="index",
    )
    groups = assign_groups(metadata, GSE55584_GROUP_RULES)
    assert groups["GSM1"] == "RA"
    assert groups["GSM2"] == "OA"
    assert DATASETS["GSE55584"]["samples"] == {"OA": 6, "RA": 10}


def test_geo_gse82107_group_assignment():
    import pandas as pd

    # Metadata shaped like the real GSE82107 series: the group is the
    # "disease state" characteristic, the source is just "synovium".
    metadata = pd.DataFrame.from_dict(
        {
            "GSM1": {
                "title": "HC-1",
                "source": "synovium",
                "characteristics": "disease state: Healthy control; tissue: synovium",
            },
            "GSM2": {
                "title": "OA-1",
                "source": "synovium",
                "characteristics": "disease state: Osteoarthritis; tissue: synovium",
            },
        },
        orient="index",
    )
    groups = assign_groups(metadata, GSE82107_GROUP_RULES)
    assert groups["GSM1"] == "Healthy"
    assert groups["GSM2"] == "OA"
    assert DATASETS["GSE82107"]["samples"] == {"Healthy": 7, "OA": 10}


def test_panel_genes_composition():
    # Cytokines first (matching the cytokine tables), then the eight
    # mechanotransduction genes.
    assert PANEL_GENES == ["IL1B", "IL6", "TNF"] + MECHANOTRANSDUCTION_GENES
    assert MECHANOTRANSDUCTION_GENES == [
        "PIEZO1",
        "TRPV4",
        "YAP1",
        "WWTR1",
        "PTGS2",
        "NLRP3",
        "CCL2",
        "CXCL8",
    ]


def test_panel_probes_verified_record():
    # PANEL_PROBES documents the annotation-derived mapping verified on
    # 2026-12-02. Every panel gene is mapped on GPL96 and GPL570; on
    # GPL91 every gene is mapped except TRPV4 (no probe on HG-U95Av2).
    assert set(PANEL_PROBES) == {"GPL96", "GPL570", "GPL91"}
    for platform in ("GPL96", "GPL570", "GPL91"):
        assert set(PANEL_PROBES[platform]) == set(PANEL_GENES)
    for platform in ("GPL96", "GPL570"):
        assert all(PANEL_PROBES[platform][gene] for gene in PANEL_GENES)
    assert PANEL_PROBES["GPL91"]["TRPV4"] == []
    assert all(
        PANEL_PROBES["GPL91"][gene] for gene in PANEL_GENES if gene != "TRPV4"
    )
    # Spot-check the exact verified probes.
    assert PANEL_PROBES["GPL96"]["PIEZO1"] == ["202771_at"]
    assert PANEL_PROBES["GPL570"]["PIEZO1"] == ["1566110_at", "1566111_at", "202771_at"]
    assert PANEL_PROBES["GPL91"]["PIEZO1"] == ["37281_at"]
    assert PANEL_PROBES["GPL96"]["IL1B"] == ["205067_at", "39402_at"]


def test_panel_table_gene_level_only(matrix_path: Path, annot_path: Path):
    df = panel_table(
        matrix_path, annot_path, genes=["GENE1", "GENE2"], group_rules=GROUP_RULES
    )
    # Gene-level rows only - no probe rows.
    assert set(df["level"]) == {"gene"}
    rows = df.set_index("gene")
    # Same hand-computed values as the cytokine table's gene rows.
    assert rows.loc["GENE1", "mean_Healthy"] == pytest.approx(3.5)
    assert rows.loc["GENE1", "mean_RA"] == pytest.approx(2.0)
    assert rows.loc["GENE2", "log2fc_RA_vs_Healthy"] == pytest.approx(4.0)


def test_panel_table_from_counts_uses_alias(tmp_path: Path):
    # The count fixture files CXCL8 under its legacy symbol IL8, as the
    # real GSE89408 matrix does; the panel row is labelled CXCL8.
    counts_text = (
        "gene\tnormal_tissue_1\tnormal_tissue_2\tOA_tissue_1\tRA_tissue_1\tRA_tissue_2\n"
        "IL1B\t7\t15\t3\t31\t31\n"
        "IL8\t1\t1\t7\t3\t3\n"
        "PIEZO1\t0\t0\t1\t1\t1\n"
    )
    counts_path = tmp_path / "counts.txt"
    counts_path.write_text(counts_text)
    assert COUNTS_GENE_ALIASES == {"CXCL8": "IL8"}
    df = panel_table_from_counts(counts_path, genes=["IL1B", "CXCL8", "PIEZO1"])
    rows = df.set_index("gene")
    assert set(rows.index) == {"IL1B", "CXCL8", "PIEZO1"}
    # IL8 values: Healthy = log2(2) = 1; OA = log2(8) = 3; RA = log2(4) = 2
    assert rows.loc["CXCL8", "mean_Healthy"] == pytest.approx(1.0)
    assert rows.loc["CXCL8", "mean_OA"] == pytest.approx(3.0)
    assert rows.loc["CXCL8", "mean_RA"] == pytest.approx(2.0)
    assert rows.loc["PIEZO1", "mean_RA"] == pytest.approx(1.0)


def test_counts_matrix_url_builder():
    assert counts_matrix_url("GSE89408").endswith(
        "series/GSE89nnn/GSE89408/suppl/GSE89408_GEO_count_matrix_rename.txt.gz"
    )
    with pytest.raises(ValueError, match="GSE55235"):
        counts_matrix_url("GSE55235")


# Known-good GSE55235 means (log2(x+1)) from the verified cytokine
# runs. IL6 and TNF have a single GPL96 probe, so their gene-level rows
# equal the known-good values; IL1B's known-good values are its
# 205067_at probe row (the gene row averages 205067_at and 39402_at).
GSE55235_KNOWN_GOOD_SINGLE_PROBE = {
    "IL6": (8.74, 5.94, 7.01),
    "TNF": (5.62, 4.51, 4.11),
}
GSE55235_IL1B_PROBE_205067 = (7.51, 6.45, 6.95)

_WORKBENCH_DATA = Path.home() / "workspace" / "workbench-data"


@pytest.mark.skipif(
    not (_WORKBENCH_DATA / "GSE55235_series_matrix.txt.gz").exists(),
    reason="real GEO data files not present (kept outside the repo)",
)
def test_geo_gse55235_panel_regression():
    matrix = _WORKBENCH_DATA / "GSE55235_series_matrix.txt.gz"
    annot = _WORKBENCH_DATA / "GPL96.annot.gz"
    rules = group_rules_for_accession("GSE55235")

    df = panel_table(matrix, annot, group_rules=rules)
    rows = df.set_index("gene")
    assert set(rows.index) == set(PANEL_GENES)
    for gene, (healthy, oa, ra) in GSE55235_KNOWN_GOOD_SINGLE_PROBE.items():
        assert round(rows.loc[gene, "mean_Healthy"], 2) == healthy
        assert round(rows.loc[gene, "mean_OA"], 2) == oa
        assert round(rows.loc[gene, "mean_RA"], 2) == ra

    # The underlying cytokine table is unchanged: IL1B's 205067_at probe
    # row still gives the known-good means, and the panel's IL1B gene
    # row is exactly that table's gene row (the two-probe average).
    cyto = cytokine_table(matrix, annot, genes=["IL1B"], group_rules=rules)
    probe_row = cyto[cyto["probe"] == "205067_at"].iloc[0]
    assert round(probe_row["mean_Healthy"], 2) == GSE55235_IL1B_PROBE_205067[0]
    assert round(probe_row["mean_OA"], 2) == GSE55235_IL1B_PROBE_205067[1]
    assert round(probe_row["mean_RA"], 2) == GSE55235_IL1B_PROBE_205067[2]
    gene_row = cyto[cyto["level"] == "gene"].iloc[0]
    for col in ("mean_Healthy", "mean_OA", "mean_RA"):
        assert rows.loc["IL1B", col] == pytest.approx(gene_row[col])


# Real-data checks for the datasets added in the 2026-12-02 expansion
# pass. Group counts are the counts verified against each series' own
# sample metadata; the pinned means are the values the live panel runs
# produced on 2026-12-02 (log2(x+1), rounded to 2 dp).
EXPANSION_DATASETS = {
    "GSE206848": {
        "annot": "GPL570.annot.gz",
        "unassigned": 0,
        "pinned": {
            ("IL6", "mean_Healthy"): 8.23,
            ("IL6", "mean_OA"): 7.00,
            ("IL6", "mean_RA"): 7.03,
            ("PIEZO1", "log2fc_RA_vs_Healthy"): 0.14,
            ("WWTR1", "log2fc_RA_vs_Healthy"): -0.84,
        },
    },
    "GSE36700": {
        "annot": "GPL570.annot.gz",
        "unassigned": 13,
        "pinned": {
            ("IL1B", "mean_OA"): 5.42,
            ("IL1B", "mean_RA"): 5.89,
            ("TRPV4", "log2fc_RA_vs_OA"): -1.27,
            ("PIEZO1", "log2fc_RA_vs_OA"): 0.24,
        },
    },
    "GSE55584": {
        "annot": "GPL96.annot.gz",
        "unassigned": 0,
        "pinned": {
            ("PIEZO1", "mean_OA"): 9.73,
            ("PIEZO1", "mean_RA"): 9.61,
            ("CXCL8", "log2fc_RA_vs_OA"): 2.44,
            ("YAP1", "log2fc_RA_vs_OA"): -0.76,
        },
    },
}


@pytest.mark.skipif(
    not all(
        (_WORKBENCH_DATA / f"{acc}_series_matrix.txt.gz").exists()
        for acc in EXPANSION_DATASETS
    ),
    reason="real GEO data files not present (kept outside the repo)",
)
def test_geo_expansion_datasets_real_data_regression():
    for accession, spec in EXPANSION_DATASETS.items():
        matrix = _WORKBENCH_DATA / f"{accession}_series_matrix.txt.gz"
        annot = _WORKBENCH_DATA / spec["annot"]
        rules = group_rules_for_accession(accession)

        _, metadata = parse_series_matrix(matrix)
        groups = assign_groups(metadata, rules)
        counts = groups.value_counts(dropna=False)
        for group, n in DATASETS[accession]["samples"].items():
            assert counts[group] == n, f"{accession} {group}"
        assert int(groups.isna().sum()) == spec["unassigned"], accession

        df = panel_table(matrix, annot, group_rules=rules)
        rows = df.set_index("gene")
        assert set(rows.index) == set(PANEL_GENES), accession
        for (gene, col), value in spec["pinned"].items():
            assert round(rows.loc[gene, col], 2) == value, f"{accession} {gene} {col}"


# ---------------------------------------------------------------------------
# Pathways (mocked httpx)
# ---------------------------------------------------------------------------


class _FakeResponse:
    def __init__(self, text: str = "", payload=None):
        self.text = text
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return self._payload


def test_string_network_parsing(monkeypatch):
    tsv = (
        "stringId_A\tstringId_B\tpreferredName_A\tpreferredName_B\tscore\n"
        "9606.E1\t9606.E2\tIL1B\tIL6\t0.9\n"
        "9606.E1\t9606.E3\tIL1B\tTNF\t0.7\n"
    )
    monkeypatch.setattr(pathways.httpx, "get", lambda url, params, timeout: _FakeResponse(text=tsv))
    interactions = pathways.string_network(["IL1B", "IL6", "TNF"])
    assert len(interactions) == 2
    assert interactions[0]["preferredName_A"] == "IL1B"
    assert interactions[1]["score"] == "0.7"


def test_string_enrichment_parsing(monkeypatch):
    payload = [{"category": "Process", "term": "GO:0006954", "p_value": 0.001}]
    monkeypatch.setattr(
        pathways.httpx, "get", lambda url, params, timeout: _FakeResponse(payload=payload)
    )
    assert pathways.string_enrichment(["IL1B"])[0]["term"] == "GO:0006954"


def test_enrichr_add_list_posts_multipart(monkeypatch):
    """addList must post multipart form data (files=), not urlencoded data=.

    Regression test: the real Enrichr API rejects the urlencoded shape with
    a 400, which the parsing-only tests could not catch.
    """
    captured = {}

    def _fake_post(url, timeout, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return _FakeResponse(payload={"userListId": 7, "shortId": "y"})

    monkeypatch.setattr(pathways.httpx, "post", _fake_post)
    user_list_id = pathways.enrichr_add_list(["IL1B", "IL6"], description="test list")
    assert user_list_id == 7
    assert "data" not in captured
    files = captured["files"]
    assert files["list"] == (None, "IL1B\nIL6")
    assert files["description"] == (None, "test list")


def test_enrichr_enrich_top_terms(monkeypatch):
    monkeypatch.setattr(
        pathways.httpx,
        "post",
        lambda url, files, timeout: _FakeResponse(payload={"userListId": 42, "shortId": "x"}),
    )
    rows = [[1, "Term A", 0.001, -2.0, -13.8, ["IL1B", "IL6"], 0.01]]
    monkeypatch.setattr(
        pathways.httpx,
        "get",
        lambda url, params, timeout: _FakeResponse(payload={"KEGG_2021_Human": rows}),
    )
    terms = pathways.enrich(["IL1B", "IL6"])
    assert terms[0]["term"] == "Term A"
    assert terms[0]["adjusted_p_value"] == 0.01
    assert terms[0]["genes"] == ["IL1B", "IL6"]


def test_pathways_network_failure_raises(monkeypatch):
    def _boom(url, params, timeout):
        raise httpx.HTTPError("connection failed")

    monkeypatch.setattr(pathways.httpx, "get", _boom)
    with pytest.raises(RuntimeError, match="failed"):
        pathways.string_network(["IL1B"])


# ---------------------------------------------------------------------------
# Sources / APA
# ---------------------------------------------------------------------------


def test_apa_reference_basic():
    source = Source(
        authors=["John A. Smith"],
        year=2020,
        title="Barometric Pressure and Joint Pain: A Review",
        venue="Journal of Rheumatology",
        doi="10.1234/xyz",
        peer_reviewed=True,
    )
    assert apa_reference(source) == (
        "Smith, J. A. (2020). Barometric pressure and joint pain: A review. "
        "*Journal of Rheumatology*. https://doi.org/10.1234/xyz"
    )


def test_apa_reference_two_authors_and_acronym():
    source = Source(
        authors=["Jane Doe", "John Smith"],
        year=2023,
        title="TRPV4 Channels in Synovial Fibroblasts",
        venue="Arthritis Research and Therapy",
        url="https://example.org/paper",
    )
    ref = apa_reference(source)
    assert ref.startswith("Doe, J., & Smith, J. (2023). TRPV4 channels in synovial fibroblasts.")
    assert "*Arthritis Research and Therapy*" in ref
    assert ref.endswith("https://example.org/paper")


def test_sources_stats_thresholds(tmp_path: Path):
    store = SourceStore(tmp_path / "sources.json")
    for i in range(30):
        store.add(
            Source(
                authors=[f"Author{i} Surname{i}"],
                year=2020,
                title=f"Paper {i}",
                venue="Some Journal",
                peer_reviewed=i < 21,
            )
        )
    stats = store.stats()
    assert stats["total"] == 30
    assert stats["peer_reviewed_pct"] == 70.0
    assert stats["meets_30"] is True
    assert stats["meets_peer_reviewed"] is True

    small = SourceStore(tmp_path / "small.json")
    small.add(Source(authors=["A B"], year=2020, title="T", peer_reviewed=True))
    small_stats = small.stats()
    assert small_stats["meets_30"] is False
    assert small_stats["meets_peer_reviewed"] is True  # 100% of 1

    bibliography = store.export_bibliography()
    assert bibliography.count("(2020)") == 30


def test_sources_seed_loads_full_library(tmp_path: Path):
    store = SourceStore(tmp_path / "sources.json")
    loaded = load_seed_sources(store)
    # 42 packet sources (41 annotated + the Section 4 joint-pressure
    # paper) + 48 addendum sources (47 new + Rock 2008, verified off the
    # packet's flagged list) + 11 from the Dec 2 widening pass (the
    # addendum's 3 excluded PMIDs re-verified on PubMed, 7 further
    # PubMed records the addendum search did not retrieve, and Qu 2021
    # verified via its publisher because it is not PubMed-indexed)
    # = 101 sources; the EBSCO fold-in then added 2 more (Kurauchi 2024,
    # Wang 2026) for 103; the Dec 2 non-peer-reviewed mining pass then
    # added a 9-item tier of preprints and conference abstracts for 112;
    # a Dec 2 forward-citation chase then added 3 more peer-reviewed
    # sources (Kondo 2023, Savadipour 2023, Guo 2024) for 115; the
    # second Dec 2 mining pass then seeded Shen 2026 (gout PIEZO1,
    # verified on PubMed) for 116.
    assert loaded == 116
    assert len(store.sources) == 116
    pmids = {s.pmid for s in store.sources if s.pmid}
    # Qu 2021 has no PMID; the Farrell 2026 bioRxiv preprint does (its
    # PubMed record is typed "Preprint"), so 107 PMIDs over 116 sources.
    assert len(pmids) == 107
    # Spot-check one source from each collection and each addendum angle
    assert "31667359" in pmids  # Dixon 2019 (packet, epidemiology)
    assert "9462173" in pmids  # Jawed/Gaffney 1997 (packet, Section 4)
    assert "24454853" in pmids  # Terao 2014 (addendum, weather vs objective)
    assert "25237168" in pmids  # Shimomura 2014 (addendum, pressure loading)
    assert "31435009" in pmids  # Solis 2019 (addendum, PIEZO1)
    assert "18587396" in pmids  # Rock 2008 (addendum, ex-flagged)
    assert "28641682" in pmids  # ICE 2017 (addendum, hypobaric)
    # Widening pass: re-verified and newly retrieved sources
    assert "30808624" in pmids  # Bottini 2019 (addendum-excluded on date)
    assert "35173631" in pmids  # de Wolde 2022 (addendum could not open PubMed)
    assert "41052077" in pmids  # Walker 2025 (addendum-excluded on outcome)
    assert "34655606" in pmids  # Wang 2022 (meteorology, RA admissions)
    assert "19997826" in pmids  # Kunitomo 2009 (hydrostatic pressure)
    assert "43100796" in pmids  # Zhang 2026 (single-cell mechanotransduction)
    assert "39608847" in pmids  # Kurauchi 2024 (EBSCO-surfaced, low-pressure pain model)
    assert "43101765" in pmids  # Wang 2026 (EBSCO-surfaced, mechanobiology review)
    assert "42999134" in pmids  # Farrell 2026 (bioRxiv preprint, PubMed-typed "Preprint")
    # Forward-citation chase (Dec 2): three new peer-reviewed sources
    assert "36693893" in pmids  # Kondo 2023 (altitude/pressure, immune features)
    assert "37459546" in pmids  # Savadipour 2023 (PIEZO1 membrane-stretch threshold)
    assert "38486990" in pmids  # Guo 2024 (GRK2/SAV1/YAP in RA FLS)
    assert "41790423" in pmids  # Shen 2026 (gout, macrophage PIEZO1)
    qu = [s for s in store.sources if s.doi == "10.12307/2021.114"]
    assert len(qu) == 1 and qu[0].pmid is None
    assert qu[0].verification_route.startswith("publisher")
    stats = store.stats()
    assert stats["total"] == 116
    assert stats["meets_30"] is True
    assert stats["meets_peer_reviewed"] is True
    # Idempotent
    assert load_seed_sources(store) == 0


def test_sources_seed_raven_assessments(tmp_path: Path):
    store = SourceStore(tmp_path / "sources.json")
    load_seed_sources(store)
    # Every seeded source carries a RAVEN assessment, a recorded
    # peer-review basis, and a verification route.
    for source in store.sources:
        assert source.raven is not None
        assert set(source.raven.criteria) == {
            "reputation",
            "ability_to_observe",
            "vested_interest",
            "expertise",
            "neutrality",
        }
        assert source.peer_reviewed_basis
        assert source.verification_route
    stats = store.stats()
    assert stats["raven_assessed"] == 116
    assert stats["raven_pass"] == 92
    assert stats["raven_flagged"] == 24
    assert stats["raven_pass"] + stats["raven_flagged"] == 116
    assert stats["peer_reviewed_pct"] == 92.2
    flagged = {entry["pmid"]: entry for entry in stats["raven_flagged_sources"]}
    # A narrative review is secondary synthesis: flagged on ability to
    # observe, honestly, and kept in the library.
    assert "ability_to_observe" in flagged["22150039"]["flags"]
    # A commercial-company author affiliation is a vested-interest flag.
    assert "vested_interest" in flagged["40107355"]["flags"]
    # Kurauchi 2024: a Kobayashi Pharmaceutical co-author on a paper
    # evaluating a Kampo drug product - vested interest, kept and flagged.
    assert "vested_interest" in flagged["39608847"]["flags"]
    # Wang 2026 is a narrative review: ability-to-observe flag.
    assert "ability_to_observe" in flagged["43101765"]["flags"]
    # The one non-PubMed source is flagged on reputation (journal not
    # internationally indexed) and identified by DOI instead of PMID.
    qu_entry = next(e for e in stats["raven_flagged_sources"] if e["doi"] == "10.12307/2021.114")
    assert "reputation" in qu_entry["flags"]


def test_sources_seed_refreshes_assessments_on_existing_entries(tmp_path: Path):
    # A store seeded before RAVEN fields existed holds bare entries;
    # re-seeding must fill in their assessments without duplicating.
    store = SourceStore(tmp_path / "sources.json")
    store.add(
        Source(
            authors=["K R Aupperle"],
            year=1999,
            title="NF-kappa B regulation by I kappa B kinase in primary fibroblast-like synoviocytes.",
            venue="Journal of immunology (Baltimore, Md. : 1950)",
            pmid="10384145",
            peer_reviewed=True,
        )
    )
    loaded = load_seed_sources(store)
    assert loaded == 115  # the other 115 seed sources are new
    assert len(store.sources) == 116
    refreshed = next(s for s in store.sources if s.pmid == "10384145")
    assert refreshed.raven is not None
    assert refreshed.raven.overall == "pass"
    assert refreshed.peer_reviewed_basis
    # And a further seed run changes nothing.
    assert load_seed_sources(store) == 0
    assert store.stats()["raven_assessed"] == 116


def test_sources_seed_nonpeer_tier(tmp_path: Path):
    store = SourceStore(tmp_path / "sources.json")
    load_seed_sources(store)
    # The Dec 2, 2026 mining pass added a non-peer-reviewed tier:
    # preprints (Research Square, bioRxiv) and conference meeting
    # abstracts (ORS, ACR Convergence), each verified at its DOI or
    # stable programme page and seeded as peer_reviewed=False with the
    # basis naming its status.
    nonpeer = [s for s in store.sources if not s.peer_reviewed]
    assert len(nonpeer) == 9
    for source in nonpeer:
        basis = source.peer_reviewed_basis.lower()
        assert "preprint" in basis or "conference" in basis
        assert source.verification_route
        # Every tier item is RAVEN-flagged, on reputation at minimum:
        # a preprint server or meeting programme is not a journal of
        # record, and the flag is recorded rather than hidden.
        assert source.raven is not None
        assert source.raven.overall == "flagged"
        assert "reputation" in source.raven.flags()
    stats = store.stats()
    assert stats["non_peer_reviewed"] == 9
    assert stats["non_peer_reviewed_pct"] == 7.8
    # The tier leaves the contract's >= 70% peer-reviewed rule intact.
    assert stats["peer_reviewed"] == 107
    assert stats["peer_reviewed_pct"] == 92.2
    assert stats["meets_peer_reviewed"] is True
    # The Farrell ORS 2024 abstract additionally discloses senior-author
    # industry relationships: flagged on vested interest as well.
    ors24 = next(s for s in nonpeer if s.url and "AM24/615" in s.url)
    assert "vested_interest" in ors24.raven.flags()
    # Dalix 2023 is the tier's nearest touch on the gap: RA FLS
    # organoids under a real pressure stimulus with an IL6 readout.
    dalix = next(s for s in nonpeer if s.authors and s.authors[0] == "E Dalix")
    assert dalix.year == 2023 and "1713" in dalix.venue


# ---------------------------------------------------------------------------
# Scaffold & checklist
# ---------------------------------------------------------------------------


def test_scaffold_word_targets():
    scaffold = paper_scaffold()
    assert 1600 <= scaffold["total_body_words"] <= 1900
    names = [s["name"] for s in scaffold["sections"]]
    assert names[0] == "Title page"
    assert "Methods" in names and "Results" in names and "References" in names
    methods = next(s for s in scaffold["sections"] if s["name"] == "Methods")
    assert len(methods["subsections"]) == 3
    results = next(s for s in scaffold["sections"] if s["name"] == "Results")
    assert len(results["figure_slots"]) == 4
    markdown = scaffold_markdown(scaffold)
    assert "PRISMA 2020 flow diagram" in markdown


def test_checklist_all_done():
    state = {
        "sources_total": 32,
        "peer_reviewed_pct": 75.0,
        "searches_recorded": 4,
        "screening_records": 200,
        "flow_counts": {"identified": 2157, "studies_included": 25},
        "cytokine_table": True,
        "string_network": True,
        "enrichr_enrichment": True,
        "scaffold": True,
    }
    items = contract_checklist(state)
    assert len(items) == 9
    assert all(item["done"] for item in items)


def test_checklist_empty_state():
    items = contract_checklist({})
    assert len(items) == 9
    assert not any(item["done"] for item in items)
    by_requirement = {i["requirement"]: i for i in items}
    assert "0 sources recorded" in by_requirement["At least 30 sources"]["detail"]


def test_checklist_gap_assessment_item():
    gap = {
        "verdict": "Central gap stands.",
        "checklist_detail": "Gap stands; floors 40 kPa in vitro, ~260-350 hPa in humans",
    }
    items = contract_checklist({"gap_assessment": gap})
    assert len(items) == 10
    last = items[-1]
    assert last["requirement"] == "Literature gap assessment recorded"
    assert last["done"] is True
    assert "40 kPa" in last["detail"]
    # Without the assessment in state, the item is absent (still 9)
    assert len(contract_checklist({})) == 9
