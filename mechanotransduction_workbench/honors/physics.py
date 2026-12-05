"""Physics, chemistry and treatment evidence for the BIOL-240 honors project.

Pure record of the quantitative preparation from the Dec 3, 2026
physics / chemistry / treatments deep-dive (see
``honors-physics-chemistry-treatments-report.md`` in the project files):
the pressure dose ladder, the measured physical constants the ladder is
judged against, the mechanosensor pharmacology, the treatment
reverse-inference results, and what three models predict at weather
scale (1-3 kPa, quasi-static). No I/O and no argumentative prose: every
entry is a measured value, a labelled calculation from cited constants,
or an explicit [ABSENT] where no study was located.

One item from the source report is deliberately NOT carried over: the
1988 'normal' synovial-fluid osmolality of 404 mmol/kg, flagged in the
report itself as physiologically implausible. No synovial osmolality
baseline is recorded here.
"""

from __future__ import annotations

import math

# ---------------------------------------------------------------------------
# Dose ladder: applied pressure stimulus vs measured inflammatory /
# signalling response, ascending by pressure. ``pressure_kpa`` is the
# headline applied magnitude; waveform and type are part of the record
# because the responses depend on them as much as on magnitude.
# ---------------------------------------------------------------------------

DOSE_LADDER: list[dict] = [
    {
        "key": "solis_2019_cyclic",
        "study": "Solis et al. 2019 (Nature)",
        "system": "Mouse bone-marrow-derived macrophages",
        "stimulus": "Cyclic hydrostatic pressure, 15 mmHg (= 2.0 kPa) amplitude, 1 Hz, 6 h (45->60 mmHg)",
        "pressure_kpa": 2.0,
        "waveform": "cyclic",
        "outcome": "positive",
        "response": (
            "Robust pro-inflammatory reprogramming (Il1b, Cxcl10, Ptgs2 up); "
            "completely Piezo1-dependent"
        ),
    },
    {
        "key": "solis_2019_static",
        "study": "Solis et al. 2019 (Nature), static arm",
        "system": "Mouse bone-marrow-derived macrophages",
        "stimulus": "Static hydrostatic pressure 45-60 mmHg (6-8 kPa), 6 h",
        "pressure_kpa": 8.0,
        "waveform": "static",
        "outcome": "null",
        "response": "No reprogramming: the response is to cyclicity, not magnitude",
    },
    {
        "key": "dalix_2023",
        "study": "Dalix et al. 2023 (ACR Convergence abstract 1713) [UNVERIFIED]",
        "system": "RA fibroblast-like synoviocyte organoids",
        "stimulus": "Compressive load ~13.3 kPa (~100 mmHg), single dose — not hydrostatic pressure",
        "pressure_kpa": 13.3,
        "waveform": "compressive",
        "outcome": "positive",
        "response": (
            "IL6 and CCL2 increased; YAP activity unchanged. Abstract-only, "
            "single dose, no n, frequency, or effect size reported: a weak "
            "benchmark, not a proven rung. UNVERIFIED (flagged 2026-12-05): "
            "repeated targeted searches located no bibliographic record for "
            "this abstract, so this rung is unconfirmed - do not cite it as "
            "a verified source"
        ),
    },
    {
        "key": "ice_2017",
        "study": "ICE Consortium 2017",
        "system": "Human volunteers in vivo (n=1,260), 8 h at 8,000-ft cabin equivalent",
        "stimulus": "~26 kPa pressure drop, sustained 8 h",
        "pressure_kpa": 26.0,
        "waveform": "sustained",
        "outcome": "null",
        "response": "IL-6 did not move",
    },
    {
        "key": "shimomura_2014",
        "study": "Shimomura et al. 2014 (Bone Joint Res)",
        "system": "Human synovial fibroblasts, 3D constructs",
        "stimulus": "40 kPa cyclic compression, 0.5 Hz",
        "pressure_kpa": 40.0,
        "waveform": "cyclic compression",
        "outcome": "positive",
        "response": "PGE2 (via COX-2), IL-6 and IL-8 up; IL1B and TNF unchanged",
    },
    {
        "key": "missing_weather_rung",
        "study": "Missing experiment [ABSENT]",
        "system": "RA synoviocytes / FLS / synovial explants",
        "stimulus": "+/-1-3 kPa, static or slow-ramp (weather scale)",
        "pressure_kpa": None,
        "waveform": "static / slow-ramp",
        "outcome": "absent",
        "response": "No located study: the weather-scale rung of the ladder is unmeasured",
    },
]

# ---------------------------------------------------------------------------
# Measured constants and physiological reference ranges.
# ---------------------------------------------------------------------------

PHYSICS_CONSTANTS: list[dict] = [
    {
        "key": "weather_stimulus",
        "name": "Weather stimulus in question",
        "value": "1-3 kPa = 7.5-22.5 mmHg",
        "unit": "kPa",
        "detail": "Over hours, quasi-static, common-mode (applied to the whole body)",
    },
    {
        "key": "water_bulk_modulus",
        "name": "Bulk modulus of water (~20 C)",
        "value": 2.2,
        "unit": "GPa",
        "detail": "Compressibility 4.5e-10 Pa^-1; synovial fluid is a dilute aqueous solution, bounded by water",
    },
    {
        "key": "volume_strain_2kpa",
        "name": "Volume strain at 2 kPa [CALC]",
        "value": 9.1e-07,
        "unit": "dimensionless",
        "detail": "dV/V = dP/K from the bulk modulus above; 4.5e-7 at 1 kPa, 1.4e-6 at 3 kPa",
    },
    {
        "key": "piezo1_t50",
        "name": "Piezo1 tension midpoint T50",
        "value": 1.4,
        "uncertainty": 0.1,
        "unit": "mN/m",
        "detail": "Lewis & Grandl 2015, eLife, DOI 10.7554/eLife.12088 (cell-attached patch, curvature minimised)",
    },
    {
        "key": "piezo1_p50",
        "name": "Piezo1 patch-clamp pressure P50",
        "value": "-15 to -40 mmHg",
        "unit": "mmHg",
        "detail": "Suction across a curved patch: a differential pressure, not common-mode",
    },
    {
        "key": "weather_membrane_tension",
        "name": "Membrane tension added by weather-scale pressure [CALC, upper bound]",
        "value": 1e-04,
        "unit": "mN/m",
        "detail": (
            "From the ~1e-6 volumetric strain and a membrane/cortex area modulus of "
            "~0.1-0.4 N/m; at equilibrium a common-mode change gives zero transmembrane "
            "pressure difference, hence zero added tension"
        ),
    },
    {
        "key": "iap_normal",
        "name": "Intra-articular pressure, normal knee (resting, gauge)",
        "value": "-2 to -10 mmHg",
        "unit": "mmHg",
        "detail": "Subatmospheric at rest",
    },
    {
        "key": "iap_ra_resting",
        "name": "Intra-articular pressure, RA knee (resting, gauge)",
        "value": "~+20 mmHg",
        "unit": "mmHg",
        "detail": "Synovial volume up to >=60 mL (vs normal 1-4 mL)",
    },
    {
        "key": "iap_ra_isometric",
        "name": "Intra-articular pressure, RA knee (isometric exercise, gauge)",
        "value": ">+100 mmHg",
        "unit": "mmHg",
        "detail": (
            "Endogenous swings of +5 to +17 kPa occur many times daily, "
            "2-17x larger and far faster than a weather change"
        ),
    },
    {
        "key": "poroelastic_tau",
        "name": "Poroelastic redistribution time, mm-scale cartilage [CALC]",
        "value": "~17 min - 1 h",
        "unit": "time",
        "detail": "tau = L^2/D with D ~ 1e-9 m^2/s: ~17 min at L=1 mm, ~1.1 h at L=2 mm; overlaps weather timescales",
    },
    {
        "key": "trpv4_osmolarity_step",
        "name": "TRPV4 laboratory activation, osmolarity step",
        "value": "-37%",
        "unit": "osmolarity change",
        "detail": (
            "Canonical assay 320 -> 200 mOsm; no located study titrates TRPV4 in "
            "synoviocytes/chondrocytes below a ~10% osmolarity step"
        ),
    },
    {
        "key": "nfkb_p65_half_time",
        "name": "NF-κB p65 nuclear translocation half-time (human chondrocytes)",
        "value": "12-13 min",
        "unit": "min",
        "detail": "After IL-1/TNF (Ding et al. 1998); downstream kinetics impose no timescale obstacle to an hours-long stimulus",
    },
]

# ---------------------------------------------------------------------------
# Mechanosensor pharmacology (chemistry). Potencies as reported.
# ---------------------------------------------------------------------------

PHARMACOLOGY: list[dict] = [
    {
        "compound": "Yoda1",
        "target": "Piezo1",
        "action": "Agonist / gating modifier (lowers mechanical threshold, slows inactivation)",
        "potency": "EC50 ~17 uM (mouse), ~27 uM (human)",
        "ec50_um_mouse": 17.0,
        "ec50_um_human": 27.0,
        "detail": "Inactive on Piezo2; solubility ~30 uM",
    },
    {
        "compound": "Jedi1",
        "target": "Piezo1",
        "action": "Agonist (peripheral blade lever)",
        "potency": "EC50 ~200 uM",
        "ec50_um": 200.0,
        "detail": "No joint in-vivo study located [ABSENT for joint systems]",
    },
    {
        "compound": "Jedi2",
        "target": "Piezo1",
        "action": "Agonist (peripheral blade lever)",
        "potency": "EC50 ~158 uM",
        "ec50_um": 158.0,
        "detail": "No joint in-vivo study located [ABSENT for joint systems]",
    },
    {
        "compound": "Dooku1",
        "target": "Piezo1 (Yoda1 site)",
        "action": "Yoda1 antagonist",
        "potency": "IC50 1.3 uM (HEK-Piezo1), 1.5 uM (HUVEC) vs Yoda1",
        "ic50_um": [1.3, 1.5],
        "detail": (
            "Does NOT block mechanically evoked or constitutive Piezo1 currents - "
            "a critical limitation as a mechanistic probe"
        ),
    },
    {
        "compound": "GsMTx4",
        "target": "Mechanosensitive channels (non-specific)",
        "action": "Blocker; partitions into the bilayer and shifts the gating curve (membrane-mediated, not pore binding)",
        "potency": "uM range (commonly 5-40 uM in cartilage work)",
        "ec50_um": None,
        "detail": "Reduced chondrocyte death in mechanically injured cartilage explants (Lee et al. PNAS 2014)",
    },
    {
        "compound": "GSK1016790A",
        "target": "TRPV4",
        "action": "Potent selective agonist",
        "potency": "Tool agonist (potency as reported in the source studies)",
        "ec50_um": None,
        "detail": (
            "In chondrocytes mimics dynamic loading: anabolic genes up, catabolic "
            "genes down, matrix accumulation up (O'Conor et al. PNAS 2014)"
        ),
    },
    {
        "compound": "HC-067047",
        "target": "TRPV4",
        "action": "Selective antagonist",
        "potency": "Tool antagonist (dose as reported in the source study)",
        "ec50_um": None,
        "detail": (
            "Intra-articular injection in rat meniscal-transection OA: reduced M1 "
            "synovial macrophage polarization via ROS/NLRP3 and slowed OA progression"
        ),
    },
    {
        "compound": "Verteporfin",
        "target": "YAP/TAZ-TEAD",
        "action": "Blocks YAP/TAZ-TEAD interaction",
        "potency": "Dose as reported in the source study",
        "ec50_um": None,
        "detail": (
            "YAP target CTGF is 19x higher in RA vs OA synovial organoids; verteporfin "
            "reduced the rat arthritic index 3.1 -> 2.0 (Caire et al. 2021). "
            "Verteporfin also has YAP-independent cytotoxic effects"
        ),
    },
]

# ---------------------------------------------------------------------------
# Treatments read backwards as pressure-mechanism probes.
# ---------------------------------------------------------------------------

TREATMENTS: list[dict] = [
    {
        "key": "a_gloves",
        "intervention": "Compression gloves (A-GLOVES RCT)",
        "n": 206,
        "exposure": "23-32 mmHg (3.1-4.3 kPa) external compression, sustained for weeks, vs loose-fitting placebo gloves",
        "result": "Null: adjusted difference 0.10 (95% CI -0.47 to 0.67; p=0.72) for hand pain",
        "effect": 0.10,
        "ci": [-0.47, 0.67],
        "detail": "RA / undifferentiated inflammatory arthritis; no difference in stiffness or function",
    },
    {
        "key": "viscosupplementation",
        "intervention": "Viscosupplementation (intra-articular hyaluronic acid, knee OA)",
        "n": 21163,
        "exposure": "Restores HA concentration / molecular weight toward normal (BMJ 2022 meta-analysis, 169 trials)",
        "result": "Pain SMD -0.08 (95% CI -0.15 to -0.02) in large placebo-controlled trials: below the minimal clinically important difference",
        "effect": -0.08,
        "ci": [-0.15, -0.02],
        "detail": "No located adequate RCT in RA [ABSENT]; use is OA-based",
    },
    {
        "key": "hbot",
        "intervention": "Hyperbaric oxygen (HBOT), RA pilot",
        "n": 10,
        "exposure": "2.0 ATA = +101 kPa gauge (~50x weather magnitude, opposite sign) plus ~10x tissue O2, 30 sessions",
        "result": "DAS28 / pain improved vs baseline at 3-6 months, uncontrolled",
        "effect": None,
        "ci": None,
        "detail": "Unusable as a pressure probe: no control arm and the O2/HIF confound dominates",
    },
]

# ---------------------------------------------------------------------------
# Model predictions at 1-3 kPa (static / slow-ramp, hours), for
# IL1B / IL6 / TNF in RA synovial tissue.
# ---------------------------------------------------------------------------

MODEL_PREDICTIONS: list[dict] = [
    {
        "model": "Linear extrapolation",
        "fold_low": 1.00,
        "fold_high": 1.05,
        "readouts": "IL6 only",
        "detail": (
            "Scaled from the 40 kPa synovial-compression anchor (IL-6 up by tens of "
            "percent to ~2x): ~5% of that response at 2 kPa. IL1B/TNF predicted 1.00 - "
            "they did not respond even at 40 kPa"
        ),
    },
    {
        "model": "Threshold (Piezo1 / TRPV4 gating)",
        "fold_low": 1.00,
        "fold_high": 1.00,
        "readouts": "IL1B, IL6, TNF",
        "detail": (
            "Weather-delivered membrane tension <= ~1e-4 mN/m vs Piezo1 T50 1.4 mN/m "
            "gives an open-probability change of ~1e-4 of maximal; TRPV4 stimulus "
            "(<<1% osmolarity) is below its ~10% floor. Prediction: fold-change 1.00"
        ),
    },
    {
        "model": "Sensitized / pre-stressed tissue",
        "fold_low": 1.01,
        "fold_high": 1.10,
        "readouts": "IL6 most likely; IL1B/TNF predicted null",
        "detail": (
            "IL-1 priming raises Piezo1 expression and resting Ca2+ and the RA FLS "
            "stiffness/YAP-TAZ loop is active, but no measured dose-response shift "
            "factor exists [ABSENT]; under any quantified version the prediction "
            "stays <= ~1.01-1.1"
        ),
    },
]

# ---------------------------------------------------------------------------
# Why is PIEZO1 flat-to-lower in RA bulk synovium? Three candidate
# explanations on record (Dec 2-3, 2026 discussion), ranked, plus the
# standing caveat. The atlas values cited are in honors/atlas.py.
# ---------------------------------------------------------------------------

PIEZO1_EXPRESSION_EXPLANATIONS: list[dict] = [
    {
        "rank": 1,
        "explanation": "Cell-composition dilution",
        "standing": "Leading explanation",
        "detail": (
            "Bulk tissue averages every cell type. PIEZO1 is highest in lining "
            "fibroblasts (AMP Phase 2: F-0 47.8% and F-4 42.0% of cells expressing; "
            "Phase 1: SC-F4 51.8%), while RA synovium is flooded with immune cells "
            "that express less of it - so the bulk average can read flat-to-lower "
            "with no per-cell change at all"
        ),
    },
    {
        "rank": 2,
        "explanation": "End-stage, treated tissue",
        "standing": "Plausible contributor",
        "detail": (
            "The bulk GEO cohorts are largely arthroplasty (joint replacement) "
            "samples from treated patients - end-stage disease, not early or "
            "actively flaring synovium"
        ),
    },
    {
        "rank": 3,
        "explanation": "True adaptive downregulation",
        "standing": "Possible, but the direct evidence points the other way",
        "detail": (
            "Chronic inflammation could in principle downregulate the channel, but "
            "the one direct regulatory data point is opposite: IL-1α UPregulates "
            "Piezo1 expression in chondrocytes (Lee et al. PNAS 2021)"
        ),
    },
]

PIEZO1_EXPRESSION_CAVEAT: str = (
    "PIEZO1 signalling is gated by membrane tension, not by expression "
    "abundance: Solis 2019 produced a full Piezo1-dependent inflammatory "
    "program with cyclic pressure, and channel mRNA level is a weak proxy "
    "for channel function. The discriminating test is per-cluster "
    "RA-vs-healthy expression (AMP Phase 1 processed files, ImmPort SDY998)"
)

DETECTION_REQUIREMENT: dict = {
    "design": (
        "Paired within-donor design: primary human RA FLS + synovial macrophages "
        "(or RA synovial explants) at +/-2 kPa - static, slow-ramp (weather-like) "
        "and 1 Hz cyclic arms, with Yoda1 / GSK1016790A positive controls"
    ),
    "method": "ddPCR (or high-replication qPCR) for IL1B/IL6/TNF mRNA plus secreted protein",
    "n_pairs_low": 25,
    "n_pairs_high": 60,
    "target_fold": 1.10,
    "detail": (
        "n ~ 25-60 donor-pairs detects/excludes a 1.10-fold IL6 change at 80% power; "
        "n ~ 8-12 pairs excludes >= 1.3-fold. Standard qPCR/ELISA (CV 15-30%, n=6) "
        "detects only ~1.5-fold and cannot discriminate the three models"
    ),
}


def dose_ladder_by_pressure() -> list[dict]:
    """Dose-ladder entries sorted by applied pressure, ascending.

    The absent weather-scale rung (``pressure_kpa`` is None) sorts last.
    """
    return sorted(
        DOSE_LADDER,
        key=lambda entry: (
            entry["pressure_kpa"] is None,
            entry["pressure_kpa"] if entry["pressure_kpa"] is not None else 0.0,
        ),
    )


def constant_by_key(key: str) -> dict:
    """Return the PHYSICS_CONSTANTS entry with the given ``key``."""
    for entry in PHYSICS_CONSTANTS:
        if entry["key"] == key:
            return entry
    raise KeyError(key)


def pharmacology_by_compound(compound: str) -> dict:
    """Return the PHARMACOLOGY entry for ``compound`` (exact name)."""
    for entry in PHARMACOLOGY:
        if entry["compound"] == compound:
            return entry
    raise KeyError(compound)


def physics_summary() -> dict:
    """Headline anchors of the physics/chemistry record, for display and tests."""
    t50 = float(constant_by_key("piezo1_t50")["value"])
    weather_tension = float(constant_by_key("weather_membrane_tension")["value"])
    positives = [e for e in DOSE_LADDER if e["outcome"] == "positive" and e["pressure_kpa"] is not None]
    synovial = [e for e in positives if "synovi" in e["system"].lower()]
    return {
        "dose_ladder_entries": len(DOSE_LADDER),
        "constants": len(PHYSICS_CONSTANTS),
        "compounds": len(PHARMACOLOGY),
        "treatments": len(TREATMENTS),
        "lowest_positive_kpa": min(e["pressure_kpa"] for e in positives),
        "lowest_positive_study": min(positives, key=lambda e: e["pressure_kpa"])["study"],
        "lowest_synovial_positive_kpa": min(e["pressure_kpa"] for e in synovial),
        "weather_range_kpa": [1.0, 3.0],
        "piezo1_t50_mn_per_m": t50,
        "weather_tension_mn_per_m": weather_tension,
        "tension_gap_orders": round(math.log10(t50 / weather_tension)),
        "max_predicted_fold": max(p["fold_high"] for p in MODEL_PREDICTIONS),
        "detection_n_pairs": [
            DETECTION_REQUIREMENT["n_pairs_low"],
            DETECTION_REQUIREMENT["n_pairs_high"],
        ],
    }
