"""STRING and Enrichr API clients for pathway analysis.

Thin synchronous wrappers around the public STRING (https://string-db.org)
and Enrichr (https://maayanlab.cloud/Enrichr) APIs. Network failures raise
RuntimeError with the underlying error message; nothing is fabricated when
a service is unreachable.
"""

from __future__ import annotations

import csv
import io

import httpx
from loguru import logger

STRING_API = "https://string-db.org/api"
ENRICHR_API = "https://maayanlab.cloud/Enrichr"
DEFAULT_TIMEOUT = 60.0


def _get(url: str, params: dict) -> httpx.Response:
    try:
        resp = httpx.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
        return resp
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Request to {url} failed: {exc}") from exc


def string_network(genes: list[str], species: int = 9606) -> list[dict]:
    """Fetch the STRING protein-protein interaction network for genes.

    Returns a list of interaction dicts (preferredName_A/B, score, and the
    STRING evidence channel scores) parsed from the TSV response.
    """
    if not genes:
        raise ValueError("At least one gene is required")
    resp = _get(
        f"{STRING_API}/tsv/network",
        {"identifiers": "%0d".join(genes), "species": species},
    )
    reader = csv.DictReader(io.StringIO(resp.text), delimiter="\t")
    interactions = [dict(row) for row in reader]
    logger.info("STRING network: {} interactions for {} genes", len(interactions), len(genes))
    return interactions


def string_enrichment(genes: list[str], species: int = 9606) -> list[dict]:
    """Fetch STRING functional enrichment for a gene list (JSON API)."""
    if not genes:
        raise ValueError("At least one gene is required")
    resp = _get(
        f"{STRING_API}/json/enrichment",
        {"identifiers": "%0d".join(genes), "species": species},
    )
    results = resp.json()
    logger.info("STRING enrichment: {} terms for {} genes", len(results), len(genes))
    return results


def enrichr_add_list(genes: list[str], description: str = "honors gene list") -> int:
    """Submit a gene list to Enrichr; returns the user list id."""
    if not genes:
        raise ValueError("At least one gene is required")
    try:
        resp = httpx.post(
            f"{ENRICHR_API}/addList",
            files={"list": (None, "\n".join(genes)), "description": (None, description)},
            timeout=DEFAULT_TIMEOUT,
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Enrichr addList failed: {exc}") from exc
    user_list_id = int(resp.json()["userListId"])
    logger.info("Enrichr list submitted: userListId={}", user_list_id)
    return user_list_id


def enrichr_enrich(user_list_id: int, library: str) -> list[list]:
    """Fetch raw enrichment rows for a submitted list and gene-set library."""
    resp = _get(
        f"{ENRICHR_API}/enrich",
        {"userListId": user_list_id, "backgroundType": library},
    )
    payload = resp.json()
    if library not in payload:
        raise RuntimeError(f"Enrichr returned no results for library {library}")
    return payload[library]


def enrich(
    genes: list[str],
    library: str = "KEGG_2021_Human",
    top: int = 10,
) -> list[dict]:
    """Convenience: submit genes to Enrichr and return the top terms.

    Each term is a dict with keys: rank, term, p_value, z_score,
    combined_score, genes, adjusted_p_value, library.
    """
    user_list_id = enrichr_add_list(genes)
    rows = enrichr_enrich(user_list_id, library)
    terms: list[dict] = []
    for row in rows[:top]:
        terms.append(
            {
                "rank": row[0],
                "term": row[1],
                "p_value": row[2],
                "z_score": row[3],
                "combined_score": row[4],
                "genes": row[5],
                "adjusted_p_value": row[6] if len(row) > 6 else None,
                "library": library,
            }
        )
    return terms
