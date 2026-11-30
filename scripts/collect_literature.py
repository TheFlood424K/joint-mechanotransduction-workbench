#!/usr/bin/env python
"""Script to collect literature for the mechanotransduction project."""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ai.orchestration import DEFAULT_QUERIES, run_full_pipeline
from src.core.database import init_db


async def main():
    """Run the literature collection pipeline."""
    print("Initializing database...")
    init_db()

    print("Starting literature collection pipeline...")
    print(f"Using {len(DEFAULT_QUERIES)} default queries")

    result = await run_full_pipeline(
        queries=DEFAULT_QUERIES,
        max_results=50,
        pdf_dir=None,  # Add path if you have local PDFs
    )

    stats = result["stats"]
    print("\n" + "="*50)
    print("PIPELINE COMPLETE")
    print("="*50)
    print(f"Papers found:       {stats.papers_found}")
    print(f"Papers processed:   {stats.papers_processed}")
    print(f"Papers failed:      {stats.papers_failed}")
    print(f"Chains extracted:   {stats.chains_extracted}")
    print(f"Chains stored:      {stats.chains_stored}")
    print(f"Duration:           {stats.duration_seconds():.1f} seconds")

    if result.get("errors"):
        print("\nErrors:")
        for err in result["errors"]:
            print(f"  - {err}")

    if result.get("warnings"):
        print("\nWarnings:")
        for warn in result["warnings"]:
            print(f"  - {warn}")

    print("\nNext steps:")
    print("  1. Run 'mechano db stats' to verify database")
    print("  2. Run 'mechano search \"PIEZO1 osteoarthritis\"' to test search")
    print("  3. Run 'mechano serve' to start the API server")


if __name__ == "__main__":
    asyncio.run(main())
