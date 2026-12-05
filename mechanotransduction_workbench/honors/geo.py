"""GEO expression module for the BIOL-240 honors project.

Downloads GEO series matrices and platform annotations from NCBI FTP (with
local caching), parses them, and summarises expression of a small gene set
(by default the contract cytokines IL1B, IL6, TNF) per sample group. The
mechanotransduction panel (:func:`panel_table` / :func:`panel_table_from_counts`)
extends that set with the sensor/effector genes PIEZO1, TRPV4, YAP1, WWTR1,
PTGS2, NLRP3, CCL2 and CXCL8.

Transform note: series-matrix values are used exactly as distributed and
then transformed with ``log2(x + 1)`` before any averaging. Group means and
log2 fold changes reported by :func:`cytokine_table` are therefore in
log2 space: a log2FC of 1.0 is a two-fold difference in (x + 1) units.
"""

from __future__ import annotations

import gzip
import re
from collections.abc import Callable
from pathlib import Path
from typing import Union

import httpx
import numpy as np
import pandas as pd
from loguru import logger

GEO_FTP = "https://ftp.ncbi.nlm.nih.gov/geo"
DEFAULT_CACHE_DIR = Path("data/honors/geo_cache")
DEFAULT_GENES = ["IL1B", "IL6", "TNF"]

# Mechanotransduction panel: the contract cytokines plus the sensor and
# effector genes of the pressure -> NF-kB -> cytokine chain (PIEZO1 and
# TRPV4 are the candidate pressure sensors, YAP1/WWTR1 the Hippo-pathway
# mechanotransducers, PTGS2/NLRP3 downstream effectors, CCL2/CXCL8 the
# chemokine readouts). PANEL_GENES keeps the cytokines first so panel
# tables line up with the cytokine tables.
MECHANOTRANSDUCTION_GENES = [
    "PIEZO1",
    "TRPV4",
    "YAP1",
    "WWTR1",
    "PTGS2",
    "NLRP3",
    "CCL2",
    "CXCL8",
]
PANEL_GENES = DEFAULT_GENES + MECHANOTRANSDUCTION_GENES

# Probe mapping for PANEL_GENES on each wired microarray platform,
# verified on 2026-12-02 by running probe_map() over the GEO platform
# annotation files (GPL96.annot.gz, GPL570.annot.gz, GPL91.annot.gz) -
# the same annotation-derived standard as the cytokine probes. The
# runtime still derives mappings from the annotation file it is given;
# this record documents what that derivation yields. One gap: TRPV4 has
# no probe on GPL91 (the HG-U95Av2 design predates the gene's
# annotation), so GSE1919 panel tables carry the other ten genes only.
PANEL_PROBES: dict[str, dict[str, list[str]]] = {
    "GPL96": {
        "IL1B": ["205067_at", "39402_at"],
        "IL6": ["205207_at"],
        "TNF": ["207113_s_at"],
        "PIEZO1": ["202771_at"],
        "TRPV4": ["219516_at"],
        "YAP1": ["213342_at"],
        "WWTR1": ["202132_at", "202133_at", "202134_s_at"],
        "PTGS2": ["204748_at"],
        "NLRP3": ["207075_at", "216015_s_at", "216016_at"],
        "CCL2": ["216598_s_at"],
        "CXCL8": ["202859_x_at", "211506_s_at"],
    },
    "GPL570": {
        "IL1B": ["205067_at", "39402_at"],
        "IL6": ["205207_at"],
        "TNF": ["207113_s_at"],
        "PIEZO1": ["1566110_at", "1566111_at", "202771_at"],
        "TRPV4": ["219516_at"],
        "YAP1": ["213342_at", "224894_at", "224895_at"],
        "WWTR1": ["202132_at", "202133_at", "202134_s_at"],
        "PTGS2": ["1554997_a_at", "204748_at"],
        "NLRP3": ["207075_at", "216015_s_at", "216016_at"],
        "CCL2": ["216598_s_at"],
        "CXCL8": ["202859_x_at", "211506_s_at"],
    },
    "GPL91": {
        "IL1B": ["1520_s_at", "39402_at"],
        "IL6": ["38299_at"],
        "TNF": ["1852_at", "259_s_at"],
        "PIEZO1": ["37281_at"],
        "TRPV4": [],
        "YAP1": ["37979_at"],
        "WWTR1": ["33876_at"],
        "PTGS2": ["1069_at"],
        "NLRP3": ["33598_r_at"],
        "CCL2": ["34375_at", "874_at", "875_g_at"],
        "CXCL8": ["1369_s_at", "35372_r_at"],
    },
}

# Gene-symbol aliases for the count-matrix path. The GSE89408 count
# matrix uses the pre-2018 symbol IL8 for CXCL8 (verified against the
# file on 2026-12-02: it has an IL8 row and no CXCL8 row). Panel rows
# are still labelled CXCL8.
COUNTS_GENE_ALIASES: dict[str, str] = {"CXCL8": "IL8"}

# Group rules for GSE55235 (synovial tissue; titles read e.g.
# "Synovial tisssue from healthy joint 1 (ND_1)"). Patterns are matched
# case-insensitively against title + source + characteristics; the first
# matching group in dict order wins.
GSE55235_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["healthy"],
    "OA": ["osteoarthritis", "osteoarthritic"],
    "RA": ["rheumatoid"],
}

# Group rules for the additional RA synovium datasets wired in on
# 2026-12-02. Each rule set was checked against the series' own sample
# metadata and reproduces the GEO group counts exactly. GSE55457 and
# GSE12021 call their control group "normal" (not "healthy") and carry
# a misspelled "osteoarthrisits" in some source names, hence the extra
# patterns.
GSE55457_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["normal"],
    "OA": ["osteoarthritis", "osteoarthrisits"],
    "RA": ["rheumatoid"],
}

GSE77298_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["healthy"],
    "RA": ["rheumatoid"],
}

GSE1919_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["normal"],
    "OA": ["osteoarthritis"],
    "RA": ["rheumatoid"],
}

GSE12021_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["normal"],
    "OA": ["osteoarthritis", "osteoarthrisits"],
    "RA": ["rheumatoid"],
}

# GSE48780 is RA-only by design (83 synovial samples, all from RA
# patients; verified from the series record on 2026-12-02). It is wired
# for RA-descriptive use only: with a single group there is no control
# or OA comparison and no fold change can be computed from it.
GSE48780_GROUP_RULES: dict[str, list[str]] = {
    "RA": ["rheumatoid"],
}

# Group rules for the three datasets added in the 2026-12-02 expansion
# pass. Each rule set was checked against the series' own sample
# metadata and reproduces the GEO group counts exactly.
#
# GSE206848 (knee synovium): the characteristics name the groups
# directly - "Normal synovium procured at autopsy" (7), "Late stage OA"
# (7), "Late stage RA" (2). The RA group is only n = 2 (late-stage,
# knee-replacement tissue), so its means carry a small-n caution (see
# the registry entry).
GSE206848_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["normal synovium"],
    "OA": ["late stage oa"],
    "RA": ["late stage ra"],
}

# GSE36700 (synovial biopsies, needle arthroscopy): the disease is in
# the source name and the "disease:" characteristic. The series also
# carries SLE (4), microcrystalline (5) and seronegative (4) arthritis
# biopsies; no pattern matches them, so they stay unassigned and out
# of the table. There is no healthy group, so OA is the reference.
GSE36700_GROUP_RULES: dict[str, list[str]] = {
    "OA": ["osteoarthritis"],
    "RA": ["rheumatoid"],
}

# GSE55584 (synovial membrane): disease named in title, source and
# "clinical status" characteristic. No healthy group, so OA is the
# reference.
GSE55584_GROUP_RULES: dict[str, list[str]] = {
    "OA": ["osteoarthritis"],
    "RA": ["rheumatoid"],
}

# Group rules for the dataset added in the second 2026-12-02
# expansion pass, checked against the series' own sample metadata.
#
# GSE82107 (synovial biopsies): the "disease state" characteristic
# names the groups directly - "Healthy control" (7) and
# "Osteoarthritis" (10). No RA group, so healthy is the reference and
# the panel's RA question is answered by the OA-vs-healthy contrast.
GSE82107_GROUP_RULES: dict[str, list[str]] = {
    "Healthy": ["healthy control"],
    "OA": ["osteoarthritis"],
}



GROUP_RULES_BY_ACCESSION: dict[str, dict[str, list[str]]] = {
    "GSE55235": GSE55235_GROUP_RULES,
    "GSE55457": GSE55457_GROUP_RULES,
    "GSE77298": GSE77298_GROUP_RULES,
    "GSE1919": GSE1919_GROUP_RULES,
    "GSE12021": GSE12021_GROUP_RULES,
    "GSE48780": GSE48780_GROUP_RULES,
    "GSE206848": GSE206848_GROUP_RULES,
    "GSE36700": GSE36700_GROUP_RULES,
    "GSE55584": GSE55584_GROUP_RULES,
    "GSE82107": GSE82107_GROUP_RULES,
}

# Verified facts about the wired datasets (checked against the GEO
# series records and the downloaded matrices on 2026-12-02). Sample
# counts are per group as assigned by the rules above. GSE12021 is
# wired through its GPL96 series matrix only, and its cohort largely
# overlaps GSE55235/GSE55457 (same EB/J patient series), so it is a
# cross-check, not an independent cohort. More precisely (registry
# notes below): GSE55457 is the Jena-centre partition of the same
# Woetzel et al. 2014 pool as GSE55235 (linked PMID 24690414 for
# both), and GSE12021 re-uses the same Jena patient identifiers, so
# agreement across the three is consistency within one cohort family,
# never independent replication. GSE48780 is wired with its
# limitation documented in its registry entry (RA-only, no comparison
# group). The 2026-12-02 expansion pass added GSE206848, GSE36700 and
# GSE55584 (all on already-verified platforms, GPL570/GPL96, so the
# PANEL_PROBES mappings apply unchanged) and rejected GSE56409: its
# samples are cultured stromal cells from synovium, skin and bone
# marrow grown under low/high serum, with no healthy group - not
# synovial-tissue expression. GSE89408 (RNA-seq) has no series-matrix
# expression table and GPL11154 has no GEO FTP annotation file, so it
# cannot use the probe-based path; it is wired separately through its
# supplementary count matrix - see COUNTS_DATASETS below. A second
# 2026-12-02 pass added GSE82107 (GPL570, so the PANEL_PROBES mappings
# apply unchanged) and rejected two more candidates: GSE327890
# (synovium RNA-seq, OA/RA/ACLR/MT), whose supplementary read-count
# file indexes rows by Ensembl ID and labels its sample columns only
# "Sample 1".."Sample 39", so no column-to-group mapping can be
# verified from the distributed files and the counts path cannot
# assign its groups; and GSE153015 (synovial biopsies, RA/OA), whose
# series matrix is distributed as median-centred normalised values
# (median 0, negative values throughout) rather than intensities, so
# the log2(x + 1) convention used for every other dataset would
# silently discard values and yield means on an incomparable scale.
DATASETS: dict[str, dict] = {
    "GSE55235": {
        "platform": "GPL96",
        "tissue": "Synovial tissue",
        "samples": {"Healthy": 10, "OA": 10, "RA": 10},
        "note": (
            "Part of the Jena cohort family: GSE55457 is the Jena-centre "
            "partition of the same Woetzel et al. 2014 pool as this series "
            "(linked PMID 24690414 for both; pool total 79 individuals), "
            "and GSE12021 re-uses the same Jena patient identifiers. Panel "
            "agreement across GSE55235/GSE55457/GSE12021 counts as "
            "cross-centre/cross-chip consistency within one cohort family "
            "only - not independent replication."
        ),
    },
    "GSE55457": {
        "platform": "GPL96",
        "tissue": "Synovial membrane",
        "samples": {"Healthy": 10, "OA": 10, "RA": 13},
        "note": (
            "Jena-centre partition of the same Woetzel et al. 2014 pool "
            "as GSE55235 (linked PMID 24690414 for both; pool total 79 "
            "individuals) - a centre split of one study, not an "
            "independent cohort. GSE12021 re-uses the same Jena patient "
            "identifiers, so neither counts as independent replication."
        ),
    },
    "GSE77298": {
        "platform": "GPL570",
        "tissue": "Synovial biopsies",
        "samples": {"Healthy": 7, "RA": 16},
    },
    "GSE1919": {
        "platform": "GPL91",
        "tissue": "Synovial tissue",
        "samples": {"Healthy": 5, "OA": 5, "RA": 5},
    },
    "GSE12021": {
        "platform": "GPL96",
        "tissue": "Synovial membrane (GPL96 subset)",
        "samples": {"Healthy": 9, "OA": 10, "RA": 12},
        "note": (
            "Earlier analysis of substantially the same Jena cohort: all "
            "29 patient identifiers in its sample titles also appear in "
            "GSE55457, and it overlaps the Woetzel et al. 2014 pool "
            "behind GSE55235/GSE55457 - not independent replication."
        ),
    },
    "GSE48780": {
        "platform": "GPL570",
        "tissue": "Synovial tissue",
        "samples": {"RA": 83},
        "note": (
            "RA-only cohort: all 83 samples are RA synovium, with no "
            "healthy or OA group, so this dataset supports RA-descriptive "
            "means only - no between-group comparison or fold change."
        ),
    },
    "GSE206848": {
        "platform": "GPL570",
        "tissue": "Knee synovium",
        "samples": {"Healthy": 7, "OA": 7, "RA": 2},
        "note": (
            "Small RA group: the RA arm is n = 2 (late-stage synovium "
            "from knee replacement; healthy is autopsy synovium), so "
            "RA means and fold changes rest on two samples and should "
            "be read with that caution."
        ),
    },
    "GSE36700": {
        "platform": "GPL570",
        "tissue": "Synovial biopsies",
        "samples": {"OA": 5, "RA": 7},
        "note": (
            "No healthy group, so OA is the reference. The series also "
            "contains SLE (4), microcrystalline (5) and seronegative (4) "
            "arthritis biopsies; the group rules leave those 13 samples "
            "unassigned and out of the table."
        ),
    },
    "GSE55584": {
        "platform": "GPL96",
        "tissue": "Synovial membrane",
        "samples": {"OA": 6, "RA": 10},
        "note": (
            "No healthy group, so OA is the reference for fold changes."
        ),
    },
    "GSE82107": {
        "platform": "GPL570",
        "tissue": "Synovial biopsies",
        "samples": {"Healthy": 7, "OA": 10},
        "note": (
            "No RA group: the contrast is OA vs healthy synovium, so "
            "this dataset speaks to the OA end of the panel only. Its "
            "7 healthy controls are titled and described exactly like "
            "GSE77298's healthy arm and give identical cytokine means, "
            "so the two series very likely share the same control "
            "samples - do not treat them as independent healthy cohorts."
        ),
    },
}

# RNA-seq datasets wired through their GEO supplementary count matrices
# instead of a series matrix. GSE89408's count file
# (GSE89408_GEO_count_matrix_rename.txt.gz) is gene-symbol indexed -
# no probes and no platform annotation - and its sample columns are
# renamed descriptively, so groups are assigned by column-name prefix.
# The file's values are the GEO-distributed normalised counts; they are
# used as distributed and transformed with log2(x + 1), the same
# transform the microarray path applies. The file also carries
# arthralgia (AG_tissue, 10) and undifferentiated arthritis
# (undiff_tissue, 6) columns; they are excluded here so the table
# matches the Healthy/OA/RA comparison of the other datasets. Column
# counts were verified against the series' own sample titles on
# 2026-12-02 (28 healthy / 22 OA / 152 RA of 218 total samples).
COUNTS_GROUP_PREFIXES: dict[str, str] = {
    "Healthy": "normal_tissue",
    "OA": "OA_tissue",
    "RA": "RA_tissue",
}

COUNTS_DATASETS: dict[str, dict] = {
    "GSE89408": {
        "platform": "GPL11154",
        "type": "RNA-seq (supplementary count matrix)",
        "tissue": "Synovial biopsies",
        "samples": {"Healthy": 28, "OA": 22, "RA": 152},
        "counts_file": "GSE89408_GEO_count_matrix_rename.txt.gz",
    },
}


def group_rules_for_accession(accession: str) -> dict[str, list[str]]:
    """Return the verified group rules for a wired GEO accession.

    Raises ValueError for accessions that have not been wired in (see
    DATASETS for the supported list and the module notes on the
    candidates that were checked and excluded).
    """
    try:
        return GROUP_RULES_BY_ACCESSION[accession]
    except KeyError:
        raise ValueError(
            f"No group rules wired for {accession}; "
            f"supported: {', '.join(sorted(GROUP_RULES_BY_ACCESSION))}"
        ) from None

GroupRules = Union[dict[str, list[str]], Callable[[pd.Series], str | None]]


def _stub(accession: str) -> str:
    """NCBI FTP stub directory for an accession, e.g. GSE55235 -> GSE55nnn."""
    match = re.match(r"^([A-Za-z]+)(\d+)$", accession)
    if not match:
        raise ValueError(f"Unrecognised accession: {accession}")
    prefix, digits = match.groups()
    head = digits[:-3] if len(digits) > 3 else ""
    return f"{prefix}{head}nnn"


def series_matrix_url(accession: str) -> str:
    return (
        f"{GEO_FTP}/series/{_stub(accession)}/{accession}/matrix/"
        f"{accession}_series_matrix.txt.gz"
    )


def platform_annot_url(platform: str) -> str:
    return f"{GEO_FTP}/platforms/{_stub(platform)}/{platform}/annot/{platform}.annot.gz"


def counts_matrix_url(accession: str) -> str:
    """GEO supplementary-file URL for a counts-wired dataset's matrix."""
    try:
        counts_file = COUNTS_DATASETS[accession]["counts_file"]
    except KeyError:
        raise ValueError(
            f"No count matrix wired for {accession}; "
            f"supported: {', '.join(sorted(COUNTS_DATASETS))}"
        ) from None
    return f"{GEO_FTP}/series/{_stub(accession)}/{accession}/suppl/{counts_file}"


def _download(url: str, dest: Path) -> Path:
    if dest.exists():
        logger.debug("Using cached file {}", dest)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading {} -> {}", url, dest)
    try:
        with httpx.stream("GET", url, timeout=120.0, follow_redirects=True) as resp:
            resp.raise_for_status()
            with dest.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    fh.write(chunk)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Failed to download {url}: {exc}") from exc
    return dest


def fetch_series_matrix(
    accession: str, cache_dir: Path | str = DEFAULT_CACHE_DIR
) -> Path:
    """Download (or fetch from cache) a GEO series matrix file."""
    dest = Path(cache_dir) / f"{accession}_series_matrix.txt.gz"
    return _download(series_matrix_url(accession), dest)


def fetch_platform_annotation(
    platform: str, cache_dir: Path | str = DEFAULT_CACHE_DIR
) -> Path:
    """Download (or fetch from cache) a GEO platform annotation file."""
    dest = Path(cache_dir) / f"{platform}.annot.gz"
    return _download(platform_annot_url(platform), dest)


def fetch_counts_matrix(
    accession: str, cache_dir: Path | str = DEFAULT_CACHE_DIR
) -> Path:
    """Download (or fetch from cache) a counts-wired dataset's count matrix."""
    url = counts_matrix_url(accession)
    dest = Path(cache_dir) / COUNTS_DATASETS[accession]["counts_file"]
    return _download(url, dest)


def _open_text(path: Path | str):
    path = Path(path)
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("rt", encoding="utf-8", errors="replace")


def _split_fields(line: str) -> list[str]:
    return [field.strip().strip('"') for field in line.rstrip("\n").split("\t")]


def parse_series_matrix(
    path: Path | str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse a GEO series matrix file.

    Returns ``(expression, metadata)``: expression is a DataFrame of raw
    values with probe ids (ID_REF) as index and sample accessions as
    columns; metadata is a DataFrame indexed by sample accession with
    ``title``, ``source`` and ``characteristics`` columns (multiple
    characteristic rows are joined with "; ").
    """
    sample_fields: dict[str, list[list[str]]] = {}

    with _open_text(path) as fh:
        for line in fh:
            if line.startswith("!series_matrix_table_begin"):
                break
            if not line.startswith("!Sample_"):
                continue
            fields = _split_fields(line)
            sample_fields.setdefault(fields[0], []).append(fields[1:])
        else:
            raise ValueError(f"No series matrix table found in {path}")

        if "!Sample_geo_accession" not in sample_fields:
            raise ValueError(f"No !Sample_geo_accession line in {path}")
        sample_ids = sample_fields["!Sample_geo_accession"][0]

        meta_rows: dict[str, dict[str, str]] = {}
        for sid in sample_ids:
            meta_rows[sid] = {"title": "", "source": "", "characteristics": ""}
        for key, column in (("!Sample_title", "title"), ("!Sample_source_name_ch1", "source")):
            for values in sample_fields.get(key, []):
                for sid, value in zip(sample_ids, values):
                    meta_rows[sid][column] = value
        characteristics: dict[str, list[str]] = {sid: [] for sid in sample_ids}
        for key, rows in sample_fields.items():
            if key.startswith("!Sample_characteristics"):
                for values in rows:
                    for sid, value in zip(sample_ids, values):
                        if value:
                            characteristics[sid].append(value)
        for sid in sample_ids:
            meta_rows[sid]["characteristics"] = "; ".join(characteristics[sid])

        table_lines = []
        for line in fh:
            if line.startswith("!series_matrix_table_end"):
                break
            if line.strip():
                table_lines.append(line)
    if not table_lines:
        raise ValueError(f"Empty series matrix table in {path}")

    header = _split_fields(table_lines[0])
    rows = [_split_fields(line) for line in table_lines[1:]]
    expression = pd.DataFrame(
        [[float(v) if v not in ("", "null") else np.nan for v in row[1:]] for row in rows],
        index=[row[0] for row in rows],
        columns=header[1:],
    )
    metadata = pd.DataFrame.from_dict(meta_rows, orient="index")
    metadata = metadata.reindex(columns=["title", "source", "characteristics"])
    logger.debug(
        "Parsed {}: {} probes x {} samples", path, expression.shape[0], expression.shape[1]
    )
    return expression, metadata


def assign_groups(metadata: pd.DataFrame, group_rules: GroupRules) -> pd.Series:
    """Assign each sample to a group.

    ``group_rules`` is either a mapping of group name -> list of substrings
    (matched case-insensitively against the sample's title, source and
    characteristics; first matching group wins) or a callable taking a
    metadata row and returning a group name (or None to leave unassigned).
    """
    assignments: dict[str, str | None] = {}
    for sid, row in metadata.iterrows():
        if callable(group_rules):
            assignments[sid] = group_rules(row)
            continue
        haystack = " ".join(
            str(row.get(col, "")) for col in ("title", "source", "characteristics")
        ).lower()
        group = None
        for name, patterns in group_rules.items():
            if any(pattern.lower() in haystack for pattern in patterns):
                group = name
                break
        assignments[sid] = group
    return pd.Series(assignments, name="group")


def probe_map(annot_path: Path | str, genes: list[str]) -> dict[str, list[str]]:
    """Map gene symbols to probe ids from a GEO platform annotation file.

    Uses the "Gene symbol" column; symbols joined by "///" are split so a
    probe is returned for every gene it measures.
    """
    wanted = set(genes)
    result: dict[str, list[str]] = {gene: [] for gene in genes}
    in_table = False
    id_idx = sym_idx = None
    with _open_text(annot_path) as fh:
        for line in fh:
            if line.startswith("!platform_table_begin"):
                in_table = True
                continue
            if line.startswith("!platform_table_end"):
                break
            if not in_table or not line.strip():
                continue
            fields = _split_fields(line)
            if id_idx is None:
                header = [f.strip() for f in fields]
                id_idx = header.index("ID")
                sym_idx = header.index("Gene symbol")
                continue
            if max(id_idx, sym_idx) >= len(fields):
                continue
            symbols = [s.strip() for s in fields[sym_idx].split("///")]
            for symbol in symbols:
                if symbol in wanted:
                    result[symbol].append(fields[id_idx])
    return result


def cytokine_table(
    matrix_path: Path | str,
    annot_path: Path | str,
    genes: list[str] = DEFAULT_GENES,
    group_rules: GroupRules = GSE55235_GROUP_RULES,
) -> pd.DataFrame:
    """Per-group mean expression for the requested genes.

    Values are transformed with log2(x + 1) before averaging (see module
    docstring). The returned tidy DataFrame has one row per probe plus one
    gene-level row per gene (probe values averaged), with columns:
    ``level`` ("probe"/"gene"), ``gene``, ``probe`` (blank for gene rows),
    ``mean_<group>`` for each group, and ``log2fc_<group>_vs_<reference>``
    for each non-reference group, where the reference is the first group in
    ``group_rules`` order.
    """
    expression, metadata = parse_series_matrix(matrix_path)
    groups = assign_groups(metadata, group_rules)
    mapping = probe_map(annot_path, genes)

    if callable(group_rules):
        group_names = sorted({g for g in groups if g is not None})
    else:
        group_names = list(group_rules.keys())
    if not group_names:
        raise ValueError("No sample groups could be assigned")
    reference = group_names[0]

    log_expr = np.log2(expression + 1)

    def summarise(level: str, gene: str, probe: str, values: pd.DataFrame) -> dict:
        row: dict = {"level": level, "gene": gene, "probe": probe}
        means = {}
        for group in group_names:
            cols = [sid for sid in groups.index if groups[sid] == group]
            means[group] = float(values[cols].mean(axis=1).mean()) if cols else float("nan")
            row[f"mean_{group}"] = means[group]
        for group in group_names[1:]:
            row[f"log2fc_{group}_vs_{reference}"] = means[group] - means[reference]
        return row

    rows: list[dict] = []
    for gene in genes:
        probes = [p for p in mapping.get(gene, []) if p in log_expr.index]
        if not probes:
            logger.warning("No probes found in matrix for gene {}", gene)
            continue
        for probe in probes:
            rows.append(summarise("probe", gene, probe, log_expr.loc[[probe]]))
        rows.append(summarise("gene", gene, "", log_expr.loc[probes]))
    return pd.DataFrame(rows)


def cytokine_table_from_counts(
    counts_path: Path | str,
    genes: list[str] = DEFAULT_GENES,
    group_prefixes: dict[str, str] = COUNTS_GROUP_PREFIXES,
    aliases: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Per-group mean expression from a GEO supplementary count matrix.

    For RNA-seq datasets whose series matrix carries no expression
    table (see COUNTS_DATASETS). The count file is gene-symbol indexed,
    so genes are looked up directly - no probe mapping. Sample columns
    are assigned to groups by name prefix (``group_prefixes``); columns
    matching no prefix are ignored. Values are used as distributed and
    transformed with log2(x + 1) before averaging, as in
    :func:`cytokine_table`. The returned tidy DataFrame has one
    gene-level row per gene with ``mean_<group>`` columns and
    ``log2fc_<group>_vs_<reference>`` columns against the first group.

    ``aliases`` maps a requested gene symbol to the symbol the count
    file actually uses (see COUNTS_GENE_ALIASES); the row is still
    labelled with the requested symbol.
    """
    counts = pd.read_csv(counts_path, sep="\t", index_col=0)
    counts.index = counts.index.astype(str)
    if counts.index.has_duplicates:  # sum any duplicated gene rows (counts are additive)
        counts = counts.groupby(level=0).sum()

    group_columns: dict[str, list[str]] = {}
    for group, prefix in group_prefixes.items():
        cols = [c for c in counts.columns if str(c).startswith(prefix)]
        if not cols:
            raise ValueError(f"No count columns found for group {group} (prefix {prefix!r})")
        group_columns[group] = cols
    group_names = list(group_prefixes.keys())
    reference = group_names[0]

    log_counts = np.log2(counts + 1)
    rows: list[dict] = []
    for gene in genes:
        lookup = gene
        if lookup not in log_counts.index and aliases and aliases.get(gene) in log_counts.index:
            lookup = aliases[gene]
        if lookup not in log_counts.index:
            raise ValueError(f"Gene {gene} not found in count matrix {counts_path}")
        row: dict = {"level": "gene", "gene": gene, "probe": ""}
        means = {}
        for group in group_names:
            means[group] = float(log_counts.loc[lookup, group_columns[group]].mean())
            row[f"mean_{group}"] = means[group]
        for group in group_names[1:]:
            row[f"log2fc_{group}_vs_{reference}"] = means[group] - means[reference]
        rows.append(row)
    return pd.DataFrame(rows)


def panel_table(
    matrix_path: Path | str,
    annot_path: Path | str,
    genes: list[str] = PANEL_GENES,
    group_rules: GroupRules = GSE55235_GROUP_RULES,
) -> pd.DataFrame:
    """Gene-level per-group means for the mechanotransduction panel.

    Runs :func:`cytokine_table` over PANEL_GENES (the contract cytokines
    plus PIEZO1, TRPV4, YAP1, WWTR1, PTGS2, NLRP3, CCL2, CXCL8) and keeps
    only the gene-level rows - one row per gene, probe values averaged,
    same log2(x + 1) convention. A gene with no probe on the platform
    (TRPV4 on GPL91) is skipped with a warning by cytokine_table and is
    simply absent from the result.
    """
    df = cytokine_table(matrix_path, annot_path, genes=genes, group_rules=group_rules)
    if df.empty:
        return df
    return df[df["level"] == "gene"].reset_index(drop=True)


def panel_table_from_counts(
    counts_path: Path | str,
    genes: list[str] = PANEL_GENES,
    group_prefixes: dict[str, str] = COUNTS_GROUP_PREFIXES,
) -> pd.DataFrame:
    """Gene-level per-group means for the panel from a count matrix.

    The counts counterpart of :func:`panel_table`, via
    :func:`cytokine_table_from_counts` with COUNTS_GENE_ALIASES applied
    (the GSE89408 matrix files CXCL8 under its legacy symbol IL8).
    """
    return cytokine_table_from_counts(
        counts_path, genes=genes, group_prefixes=group_prefixes, aliases=COUNTS_GENE_ALIASES
    )


def table_to_markdown(df: pd.DataFrame, float_format: str = "%.2f") -> str:
    """Render a DataFrame as a GitHub-style markdown table."""
    headers = [str(c) for c in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for _, row in df.iterrows():
        cells = []
        for value in row:
            if isinstance(value, float):
                cells.append(float_format % value if pd.notna(value) else "")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def table_to_csv(df: pd.DataFrame, path: Path | str) -> Path:
    """Write a DataFrame to CSV and return the path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path
