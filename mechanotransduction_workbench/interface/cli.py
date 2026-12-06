"""CLI for Mechanotransduction Workbench."""

from __future__ import annotations

import asyncio
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, TextColumn
from rich.spinner import Spinner
from rich.table import Table

from mechanotransduction_workbench.ai.orchestration import (
    DEFAULT_QUERIES,
    run_full_pipeline,
)
from mechanotransduction_workbench.ai.pdf_ingest import ingest_pdf_directory
from mechanotransduction_workbench.ai.pubmed_client import PubMedClient
from mechanotransduction_workbench.ai.semantic_scholar_client import SemanticScholarClient
from mechanotransduction_workbench.ai.synthesis import (
    detect_contradictions,
    export_review_markdown,
    generate_comparison_table,
    generate_literature_review,
)
from mechanotransduction_workbench.core.database import (
    CausalChainORM,
    CytokineOutputORM,
    TransducerORM,
    init_db,
)
from mechanotransduction_workbench.core.models import (
    ChannelType,
    Cytokine,
    StimulusType,
)

app = typer.Typer(
    name="mechano",
    help="Mechanotransduction Workbench - AI-powered research workspace",
    add_completion=False,
)
console = Console()


# Initialize database on startup
@app.callback()
def callback():
    """Initialize database."""
    init_db()


# Literature commands
lit_app = typer.Typer(name="lit", help="Literature search and management")
app.add_typer(lit_app)


@lit_app.command("search")
def lit_search(
    query: str = typer.Argument(..., help="Search query"),
    max_results: int = typer.Option(20, "--max", "-m", help="Maximum results"),
    source: str = typer.Option("both", "--source", "-s", help="Source: pubmed, semantic_scholar, both"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output JSON file"),
):
    """Search PubMed and/or Semantic Scholar."""

    async def _search():
        papers = []

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Searching...", total=None)

            if source in ["pubmed", "both"]:
                progress.update(task, description="Searching PubMed...")
                async with PubMedClient() as client:
                    pmids = await client.search(query, max_results=max_results)
                    pubmed_papers = await client.fetch_details(pmids)
                    papers.extend(pubmed_papers)

            if source in ["semantic_scholar", "both"]:
                progress.update(task, description="Searching Semantic Scholar...")
                async with SemanticScholarClient() as client:
                    scholar_papers = await client.search(query, max_results=max_results)
                    papers.extend(scholar_papers)

        # Deduplicate
        seen = set()
        unique = []
        for p in papers:
            key = p.pmid or p.doi or p.title[:50]
            if key not in seen:
                seen.add(key)
                unique.append(p)

        console.print(f"[green]Found {len(unique)} unique papers[/green]")

        # Display results
        table = Table(title=f"Search Results: {query}")
        table.add_column("PMID/DOI", style="cyan")
        table.add_column("Title", style="white", max_width=60)
        table.add_column("Journal", style="yellow", max_width=30)
        table.add_column("Year", style="magenta")
        table.add_column("Source", style="green")

        for p in unique[:20]:
            identifier = p.pmid or p.doi or "N/A"
            table.add_row(
                identifier,
                p.title[:60],
                p.journal or "N/A",
                str(p.publication_year) if p.publication_year else "N/A",
                "PubMed" if p.pmid else "Semantic Scholar",
            )

        console.print(table)

        if output:
            import json
            data = [
                {
                    "id": str(p.id),
                    "pmid": p.pmid,
                    "doi": p.doi,
                    "title": p.title,
                    "authors": p.authors,
                    "journal": p.journal,
                    "year": p.publication_year,
                    "abstract": p.abstract,
                }
                for p in unique
            ]
            output.write_text(json.dumps(data, indent=2))
            console.print(f"[green]Results saved to {output}[/green]")

    asyncio.run(_search())


@lit_app.command("import-pdfs")
def lit_import_pdfs(
    pdf_dir: Path = typer.Argument(..., help="Directory containing PDFs"),
    pattern: str = typer.Option("*.pdf", "--pattern", "-p", help="File pattern"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output JSON file"),
):
    """Import papers from local PDF files."""

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("Importing PDFs...", total=None)
        results = ingest_pdf_directory(pdf_dir, pattern)

    console.print(f"[green]Processed {len(results)} PDFs[/green]")

    if output:
        import json
        output.write_text(json.dumps(results, indent=2, default=str))
        console.print(f"[green]Results saved to {output}[/green]")


# Pipeline commands
pipeline_app = typer.Typer(name="pipeline", help="Extraction pipelines")
app.add_typer(pipeline_app)


@pipeline_app.command("run")
def pipeline_run(
    queries: list[str] | None = typer.Option(None, "--query", "-q", help="Search queries (can repeat)"),
    max_results: int = typer.Option(50, "--max", "-m", help="Max results per query"),
    pdf_dir: Path | None = typer.Option(None, "--pdf-dir", help="Directory with PDFs to import"),
    sync: bool = typer.Option(False, "--sync", help="Run synchronously (wait for completion)"),
):
    """Run the full literature extraction pipeline."""

    query_list = queries or DEFAULT_QUERIES
    pdf_dir_path = pdf_dir if pdf_dir else None

    console.print(Panel.fit(
        f"[bold]Running Literature Pipeline[/bold]\n"
        f"Queries: {len(query_list)}\n"
        f"Max results/query: {max_results}\n"
        f"PDF dir: {pdf_dir_path or 'None'}\n"
        f"Mode: {'Synchronous' if sync else 'Background'}",
        title="Pipeline Configuration"
    ))

    async def _run():
        if sync:
            with Progress(
                TextColumn("[progress.description]{task.description}"),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                progress.add_task("Running pipeline...", total=None)
                result = await run_full_pipeline(query_list, max_results, pdf_dir_path)
        else:
            # For background, we'd need a task queue - simplified here
            result = await run_full_pipeline(query_list, max_results, pdf_dir_path)

        stats = result["stats"]
        console.print("\n[bold green]Pipeline Complete![/bold green]")

        stats_table = Table(title="Pipeline Statistics")
        stats_table.add_column("Metric", style="cyan")
        stats_table.add_column("Value", style="white")

        stats_table.add_row("Papers Found", str(stats.papers_found))
        stats_table.add_row("Papers Processed", str(stats.papers_processed))
        stats_table.add_row("Papers Failed", str(stats.papers_failed))
        stats_table.add_row("Chains Extracted", str(stats.chains_extracted))
        stats_table.add_row("Chains Stored", str(stats.chains_stored))
        stats_table.add_row("Duration (s)", f"{stats.duration_seconds():.1f}")

        console.print(stats_table)

        if result.get("errors"):
            console.print("\n[bold red]Errors:[/bold red]")
            for err in result["errors"]:
                console.print(f"  - {err}")

    asyncio.run(_run())


# Database commands
db_app = typer.Typer(name="db", help="Database operations")
app.add_typer(db_app)


@db_app.command("init")
def db_init():
    """Initialize database tables."""
    init_db()
    console.print("[green]Database initialized[/green]")


@db_app.command("stats")
def db_stats():
    """Show database statistics."""
    from mechanotransduction_workbench.core.database import PaperORM, get_db

    db = next(get_db())
    try:
        paper_count = db.query(PaperORM).count()
        chain_count = db.query(CausalChainORM).count()

        # Channel distribution
        from sqlalchemy import func
        db.query(
            CausalChainORM.transducers.any().label("has_transducers")
        ).count()

        # More detailed stats
        from mechanotransduction_workbench.core.database import TransducerORM
        channel_dist = db.query(
            TransducerORM.channel, func.count(TransducerORM.id)
        ).group_by(TransducerORM.channel).all()

        console.print(Panel.fit(
            f"[bold]Database Statistics[/bold]\n"
            f"Papers: {paper_count}\n"
            f"Causal Chains: {chain_count}",
            title="Database Stats"
        ))

        if channel_dist:
            table = Table(title="Channel Distribution")
            table.add_column("Channel", style="cyan")
            table.add_column("Count", style="white")
            for channel, count in channel_dist:
                table.add_row(channel.value, str(count))
            console.print(table)

    finally:
        db.close()


# Synthesis commands
synth_app = typer.Typer(name="synth", help="Synthesis and analysis tools")
app.add_typer(synth_app)


@synth_app.command("compare")
def synth_compare(
    paper_ids: list[str] | None = typer.Option(None, "--id", help="Paper IDs to compare (default: all)"),
    focus_channels: list[str] | None = typer.Option(None, "--channel", "-c", help="Focus channels"),
    focus_cytokines: list[str] | None = typer.Option(None, "--cytokine", "-k", help="Focus cytokines"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output Markdown file"),
):
    """Generate comparative table across papers."""

    async def _compare():
        from mechanotransduction_workbench.core.database import PaperORM, get_db, orm_to_paper

        db = next(get_db())
        try:
            query = db.query(PaperORM)
            if paper_ids:
                query = query.filter(PaperORM.id.in_(paper_ids))
            papers_orm = query.all()
            papers = [orm_to_paper(p) for p in papers_orm]
        finally:
            db.close()

        if not papers:
            console.print("[red]No papers found[/red]")
            return

        console.print(f"Generating comparison table for {len(papers)} papers...")

        fc = [ChannelType(c) for c in focus_channels] if focus_channels else None
        fk = [Cytokine(c) for c in focus_cytokines] if focus_cytokines else None

        table_md = await generate_comparison_table(papers, fc, fk)

        console.print(table_md)

        if output:
            output.write_text(table_md)
            console.print(f"\n[green]Table saved to {output}[/green]")

    asyncio.run(_compare())


@synth_app.command("contradictions")
def synth_contradictions(
    paper_ids: list[str] | None = typer.Option(None, "--id", help="Paper IDs (default: all)"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output JSON file"),
):
    """Detect contradictions across papers."""

    async def _contradictions():
        from mechanotransduction_workbench.core.database import PaperORM, get_db, orm_to_paper

        db = next(get_db())
        try:
            query = db.query(PaperORM)
            if paper_ids:
                query = query.filter(PaperORM.id.in_(paper_ids))
            papers_orm = query.all()
            papers = [orm_to_paper(p) for p in papers_orm]
        finally:
            db.close()

        if not papers:
            console.print("[red]No papers found[/red]")
            return

        console.print(f"Analyzing {len(papers)} papers for contradictions...")

        contradictions = await detect_contradictions(papers)

        if not contradictions:
            console.print("[green]No contradictions detected[/green]")
            return

        console.print(f"\n[bold red]Found {len(contradictions)} potential contradictions:[/bold red]\n")

        for i, c in enumerate(contradictions, 1):
            severity_color = "red" if c.severity == "high" else "yellow" if c.severity == "medium" else "blue"
            console.print(Panel(
                f"[bold]{c.description}[/bold]\n\n"
                f"Channel: {c.channel or 'N/A'}\n"
                f"Cytokine: {c.cytokine or 'N/A'}\n"
                f"Condition: {c.condition or 'N/A'}\n"
                f"Severity: [{severity_color}]{c.severity.upper()}[/{severity_color}]\n"
                f"Papers: {', '.join(c.papers_involved[:5])}{'...' if len(c.papers_involved) > 5 else ''}",
                title=f"Contradiction {i}",
                border_style=severity_color,
            ))

        if output:
            import json
            data = [
                {
                    "description": c.description,
                    "papers_involved": c.papers_involved,
                    "channel": c.channel,
                    "cytokine": c.cytokine,
                    "condition": c.condition,
                    "severity": c.severity,
                    "details": c.details,
                }
                for c in contradictions
            ]
            output.write_text(json.dumps(data, indent=2))
            console.print(f"\n[green]Results saved to {output}[/green]")

    asyncio.run(_contradictions())


@synth_app.command("review")
def synth_review(
    paper_ids: list[str] | None = typer.Option(None, "--id", help="Paper IDs (default: all)"),
    topic: str = typer.Option("Mechanosensitive Ion Channels in Rheumatic Conditions", "--topic", "-t", help="Review topic"),
    sections: list[str] | None = typer.Option(None, "--section", "-s", help="Specific sections to generate"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output Markdown file"),
):
    """Generate a literature review."""

    async def _review():
        from mechanotransduction_workbench.core.database import PaperORM, get_db, orm_to_paper

        db = next(get_db())
        try:
            query = db.query(PaperORM)
            if paper_ids:
                query = query.filter(PaperORM.id.in_(paper_ids))
            papers_orm = query.all()
            papers = [orm_to_paper(p) for p in papers_orm]
        finally:
            db.close()

        if not papers:
            console.print("[red]No papers found[/red]")
            return

        console.print(f"Generating literature review for {len(papers)} papers...")
        console.print(f"Topic: {topic}")

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Generating review sections...", total=None)
            review_sections = await generate_literature_review(papers, topic, sections)

        console.print(f"\n[green]Generated {len(review_sections)} sections[/green]")

        # Show summary
        table = Table(title="Review Sections")
        table.add_column("Section", style="cyan")
        table.add_column("Words", style="white")
        table.add_column("Citations", style="yellow")

        total_words = 0
        for s in review_sections:
            table.add_row(s.title, str(s.word_count), str(len(s.citations)))
            total_words += s.word_count

        console.print(table)
        console.print(f"\nTotal words: {total_words}")

        if output:
            # Export full markdown
            markdown = await export_review_markdown(
                review_sections, topic, ["Researcher"], "", papers
            )
            output.write_text(markdown)
            console.print(f"\n[green]Review saved to {output}[/green]")

    asyncio.run(_review())


# Phase 4: Presentation & Compilation Commands
@app.command("presentation")
def presentation(
    paper_ids: list[str] | None = typer.Option(None, "--id", help="Paper IDs (default: all)"),
    output: Path = typer.Option("./output/presentation.html", "--output", "-o", help="Output HTML file"),
    title: str = typer.Option("Mechanotransduction Workbench: Pressure-Mediated Joint Pathology", "--title", "-t", help="Presentation title"),
    authors: list[str] | None = typer.Option(None, "--author", "-a", help="Author names"),
):
    """Generate a symposium presentation (Phase 4)."""

    async def _presentation():
        from mechanotransduction_workbench.ai.presentation import (
            generate_symposium_presentation,
        )
        from mechanotransduction_workbench.core.database import PaperORM, get_db, orm_to_paper

        db = next(get_db())
        try:
            query = db.query(PaperORM)
            if paper_ids:
                query = query.filter(PaperORM.id.in_(paper_ids))
            papers_orm = query.all()
            papers = [orm_to_paper(p) for p in papers_orm]
        finally:
            db.close()

        if not papers:
            console.print("[red]No papers found[/red]")
            return

        console.print(f"[bold]Generating symposium presentation for {len(papers)} papers...[/bold]")

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Compiling presentation...", total=None)
            result = await generate_symposium_presentation(
                papers=papers,
                output_path=str(output),
                title=title,
                authors=authors or ["Undergraduate Research Team"],
                verify_integrity=True,
            )

        console.print(f"\n[green]Presentation generated: {len(result.slides)} slides[/green]")
        console.print(f"Integrity verified: {result.integrity_verified}")
        if result.warnings:
            console.print(f"[yellow]Warnings: {len(result.warnings)}[/yellow]")
        console.print(f"[green]Saved to: {output}[/green]")

    asyncio.run(_presentation())


@app.command("compile")
def compile_review(
    paper_ids: list[str] | None = typer.Option(None, "--id", help="Paper IDs (default: all)"),
    output: Path = typer.Option("./output/main_review.md", "--output", "-o", help="Output Markdown file"),
    topic: str = typer.Option("Mechanosensitive Ion Channels in Rheumatic Conditions", "--topic", "-t", help="Review topic"),
    strict: bool = typer.Option(True, "--strict/--no-strict", help="Strict integrity verification"),
):
    """Compile core text with integrity verification (Phase 4)."""

    async def _compile():
        from mechanotransduction_workbench.ai.compilation import compile_review_with_integrity
        from mechanotransduction_workbench.core.database import PaperORM, get_db, orm_to_paper

        db = next(get_db())
        try:
            query = db.query(PaperORM)
            if paper_ids:
                query = query.filter(PaperORM.id.in_(paper_ids))
            papers_orm = query.all()
            papers = [orm_to_paper(p) for p in papers_orm]
        finally:
            db.close()

        if not papers:
            console.print("[red]No papers found[/red]")
            return

        console.print(f"[bold]Compiling core text for {len(papers)} papers...[/bold]")
        console.print(f"Topic: {topic}")

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Compiling text...", total=None)
            result = await compile_review_with_integrity(
                papers=papers,
                topic=topic,
                output_path=str(output),
                strict=strict,
            )

        console.print("\n[green]Compilation complete![/green]")
        console.print(f"  Words: {result.word_count}")
        console.print(f"  Sections: {result.section_count}")
        console.print(f"  Integrity: {result.integrity_report.get('status', 'unknown')}")
        if result.errors:
            console.print(f"[red]  Errors: {len(result.errors)}[/red]")
        if result.warnings:
            console.print(f"[yellow]  Warnings: {len(result.warnings)}[/yellow]")
        console.print(f"  Saved to: {output}")

    asyncio.run(_compile())


@app.command("report")
def full_report(
    output_dir: Path = typer.Option("./output", "--output", "-o", help="Output directory"),
    topic: str = typer.Option("Mechanosensitive Ion Channels in Rheumatic Conditions", "--topic", "-t", help="Review topic"),
):
    """Generate the complete final report package (Phase 4)."""

    async def _report():
        from mechanotransduction_workbench.ai.compilation import generate_final_report
        from mechanotransduction_workbench.core.database import PaperORM, get_db, orm_to_paper

        db = next(get_db())
        try:
            papers_orm = db.query(PaperORM).all()
            papers = [orm_to_paper(p) for p in papers_orm]
        finally:
            db.close()

        if not papers:
            console.print("[red]No papers found in database[/red]")
            return

        console.print(f"[bold]Generating final report package for {len(papers)} papers...[/bold]")

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Generating report package...", total=None)
            paths = await generate_final_report(
                papers=papers,
                output_dir=str(output_dir),
                topic=topic,
            )

        console.print(f"\n[green]Report package generated in {output_dir}[/green]")
        for name, path in paths.items():
            console.print(f"  {name}: {path}")

    asyncio.run(_report())


# Server command
@app.command("serve")
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Host to bind"),
    port: int = typer.Option(8000, "--port", "-p", help="Port to bind"),
    reload: bool = typer.Option(False, "--reload", help="Enable auto-reload"),
):
    """Start the FastAPI server."""
    import uvicorn

    console.print(f"[green]Starting server on http://{host}:{port}[/green]")
    uvicorn.run(
        "src.interface.main:app",
        host=host,
        port=port,
        reload=reload,
    )


# Vector search command
@app.command("search")
def search(
    query: str = typer.Argument(..., help="Search query"),
    type: str = typer.Option("papers", "--type", "-t", help="Search type: papers or chains"),
    k: int = typer.Option(10, "--top", "-k", help="Number of results"),
):
    """Semantic search using vector embeddings."""

    from mechanotransduction_workbench.core.database import PaperORM, get_db
    from mechanotransduction_workbench.core.vector_store import get_vector_store

    vector_store = get_vector_store()
    db = next(get_db())

    try:
        if type == "papers":
            results = vector_store.search_papers(query, k=k)
            console.print(f"[bold]Paper search results for:[/bold] {query}\n")

            table = Table()
            table.add_column("Similarity", style="cyan")
            table.add_column("Title", style="white", max_width=70)
            table.add_column("PMID", style="yellow")
            table.add_column("Year", style="magenta")

            for paper_id, distance in results:
                paper = db.query(PaperORM).filter(PaperORM.id == paper_id).first()
                if paper:
                    sim = 1.0 - distance
                    table.add_row(
                        f"{sim:.3f}",
                        paper.title[:70],
                        paper.pmid or "N/A",
                        str(paper.publication_year) if paper.publication_year else "N/A",
                    )
            console.print(table)

        elif type == "chains":
            results = vector_store.search_chains(query, k=k)
            console.print(f"[bold]Chain search results for:[/bold] {query}\n")

            table = Table()
            table.add_column("Similarity", style="cyan")
            table.add_column("Stimulus", style="white", max_width=40)
            table.add_column("Channels", style="yellow")
            table.add_column("Cytokines", style="magenta")

            for chain_id, distance in results:
                chain = db.query(CausalChainORM).filter(CausalChainORM.id == chain_id).first()
                if chain:
                    sim = 1.0 - distance
                    channels = ", ".join(t.channel.value for t in chain.transducers[:3])
                    cytokines = ", ".join(c.cytokine.value for c in chain.cytokine_outputs[:3])
                    table.add_row(
                        f"{sim:.3f}",
                        f"{chain.stimulus_type.value} ({chain.stimulus_magnitude} {chain.stimulus_unit})",
                        channels,
                        cytokines,
                    )
            console.print(table)

        else:
            console.print(f"[red]Unknown search type: {type}[/red]")

    finally:
        db.close()
        # Do NOT close vector_store — it's a shared singleton used by API endpoints


# Pathway tracing command
@app.command("trace")
def trace_pathway(
    stimulus_type: str = typer.Argument(..., help="Stimulus type (e.g., fluid_shear_stress)"),
    channel: str = typer.Argument(..., help="Channel (e.g., PIEZO1)"),
    cytokine: str = typer.Argument(..., help="Target cytokine (e.g., IL-6)"),
):
    """Trace a causal pathway from stimulus to cytokine."""
    from mechanotransduction_workbench.core.database import get_db
    from mechanotransduction_workbench.core.models import ChannelType, Cytokine

    db = next(get_db())
    try:
        # Find chains matching the criteria
        query = db.query(CausalChainORM)

        try:
            stim_enum = StimulusType(stimulus_type)
            query = query.filter(CausalChainORM.stimulus_type == stim_enum)
        except ValueError:
            console.print(f"[red]Invalid stimulus type. Valid: {[s.value for s in StimulusType]}[/red]")
            return

        try:
            chan_enum = ChannelType(channel)
            query = query.filter(CausalChainORM.transducers.any(
                TransducerORM.channel == chan_enum
            ))
        except ValueError:
            console.print(f"[red]Invalid channel. Valid: {[c.value for c in ChannelType]}[/red]")
            return

        try:
            cyt_enum = Cytokine(cytokine)
            query = query.filter(CausalChainORM.cytokine_outputs.any(
                CytokineOutputORM.cytokine == cyt_enum
            ))
        except ValueError:
            console.print(f"[red]Invalid cytokine. Valid: {[c.value for c in Cytokine]}[/red]")
            return

        chains = query.all()

        if not chains:
            console.print("[yellow]No matching chains found[/yellow]")
            return

        console.print(f"[green]Found {len(chains)} matching pathway(s)[/green]\n")

        for i, chain in enumerate(chains, 1):
            console.print(Panel(
                "\n".join([
                    f"[bold]Stimulus:[/bold] {chain.stimulus_type.value} ({chain.stimulus_magnitude} {chain.stimulus_unit})",
                    f"[bold]Cell Type:[/bold] {chain.cell_type.value if chain.cell_type else 'Unknown'}",
                    f"[bold]Disease Context:[/bold] {chain.disease_context.value if chain.disease_context else 'Unknown'}",
                    f"[bold]Validated:[/bold] {'Yes' if chain.is_validated else 'No'}",
                    "",
                    *[f"  → {t.channel.value}" + (f" [{t.pharmacological_modulation or t.genetic_modulation}]" if t.pharmacological_modulation or t.genetic_modulation else "") for t in chain.transducers],
                    *[f"  → {s.signal_type}" for s in chain.signals],
                    *[f"  → {tf.factor.value}" + (f" ({tf.fold_change:.1f}x)" if tf.fold_change else "") for tf in chain.transcription_factors],
                    *[f"  → {c.cytokine.value}" + (f" ({c.fold_change:.1f}x)" if c.fold_change else "") for c in chain.cytokine_outputs],
                ]),
                title=f"Pathway {i} (Paper: {chain.paper_id[:8]})",
                border_style="cyan",
            ))

    finally:
        db.close()


# Honors project commands (BIOL-240 contract deliverables)
honors_app = typer.Typer(name="honors", help="Honors project: PRISMA, GEO, pathways, sources")
app.add_typer(honors_app)


@honors_app.command("prisma-seed")
def honors_prisma_seed(
    store_path: Path = typer.Option(Path("data/honors/prisma.json"), "--store", help="PRISMA store path"),
):
    """Load the recorded honors searches into the PRISMA store."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore, load_seed

    store = PrismaStore(store_path)
    loaded = load_seed(store)
    console.print(f"[green]Seeded {loaded} new searches[/green] ({len(store.searches)} total in {store_path})")


@honors_app.command("prisma-seed-supplementary")
def honors_prisma_seed_supplementary(
    store_path: Path = typer.Option(
        Path("data/honors/prisma_supplementary.json"),
        "--store",
        help="Supplementary PRISMA store path (kept separate from the main funnel)",
    ),
):
    """Load the supplementary searches (strings 3a-3c) into their own PRISMA store."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore, load_seed_supplementary

    store = PrismaStore(store_path)
    loaded = load_seed_supplementary(store)
    console.print(
        f"[green]Seeded {loaded} new supplementary searches[/green] "
        f"({len(store.searches)} total in {store_path})"
    )


@honors_app.command("prisma-dedup")
def honors_prisma_dedup(
    main_only: bool = typer.Option(True, "--main-only/--all-searches", help="Use main 3 strings only or all searches"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output deduped papers JSON file"),
):
    """Run PubMed searches from seed data, deduplicate by PMID/DOI, and print PRISMA counts."""
    from mechanotransduction_workbench.honors.prisma import run_prisma_dedup

    async def _run():
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Running PRISMA deduplication...", total=None)
            result = await run_prisma_dedup(main_only=main_only)
            progress.update(task, completed=True)
            return result

    result = asyncio.run(_run())

    table = Table(title="PRISMA Deduplication Results")
    table.add_column("Metric", style="cyan")
    table.add_column("Count", style="white")
    table.add_row("Identified (total hits)", str(result["identified_total"]))
    table.add_row("Duplicates removed", str(result["duplicates_removed"]))
    table.add_row("Records to screen", str(result["records_to_screen"]))
    console.print(table)

    console.print("\n[bold]Per-search counts:[/bold]")
    for label, count in result["per_search_counts"].items():
        console.print(f"  {label}: {count}")

    if output:
        import json
        output.write_text(json.dumps(result["papers"], indent=2))
        console.print(f"\n[green]Deduped papers saved to {output}[/green]")


@honors_app.command("prisma-flow")
def honors_prisma_flow(
    store_path: Path = typer.Option(Path("data/honors/prisma.json"), "--store", help="PRISMA store path"),
):
    """Print the PRISMA 2020 flow counts from the store."""
    from mechanotransduction_workbench.honors.prisma import PrismaStore

    store = PrismaStore(store_path)
    counts = store.flow_counts()

    table = Table(title="PRISMA 2020 Flow")
    table.add_column("Stage", style="cyan")
    table.add_column("Count", style="white")
    table.add_row("Records identified", str(counts["identified"]))
    table.add_row("Duplicates removed", str(counts["duplicates_removed"]))
    table.add_row("Records screened", str(counts["records_screened"]))
    table.add_row("Records excluded at screening", str(counts["records_excluded_screening"]))
    table.add_row("Reports sought", str(counts["reports_sought"]))
    table.add_row("Reports not retrieved", str(counts["reports_not_retrieved"]))
    table.add_row("Reports assessed", str(counts["reports_assessed"]))
    table.add_row("Reports excluded at full text", str(counts["reports_excluded_fulltext"]))
    table.add_row("Studies included", str(counts["studies_included"]))
    console.print(table)

    if counts["exclusion_reasons"]:
        console.print("[bold]Full-text exclusion reasons:[/bold]")
        for reason, n in counts["exclusion_reasons"].items():
            console.print(f"  - {reason}: {n}")

    console.print("\n" + store.render_flow_text())


@honors_app.command("prisma-flowdiagram")
def honors_prisma_flowdiagram(
    output: Path = typer.Option(Path("data/honors/prisma_flowdiagram.json"), "--output", "-o", help="Output JSON file for https://estech.shinyapps.io/prisma_flowdiagram/"),
    duplicates_removed: int = typer.Option(None, "--duplicates-removed", help="Duplicates removed (from dedup run)"),
    screening_total: int = typer.Option(None, "--screening-total", help="Records screened (title/abstract)"),
    screening_excluded: int = typer.Option(None, "--screening-excluded", help="Records excluded at screening"),
    eligibility_total: int = typer.Option(None, "--eligibility-total", help="Reports sought for full text"),
    eligibility_excluded: int = typer.Option(None, "--eligibility-excluded", help="Reports excluded at full text"),
    included_studies: int = typer.Option(None, "--included-studies", help="Final studies included"),
    cap_exclusions: int = typer.Option(0, "--cap-exclusions", help="Cold atmospheric plasma exclusions"),
):
    """Export PRISMA 2020 flow-diagram JSON for https://estech.shinyapps.io/prisma_flowdiagram/

    Pre-filled identification counts from locked seed strings (3,570 total).
    Leave screening/eligibility/inclusion counts blank (None) if not yet run.
    """
    from mechanotransduction_workbench.honors.prisma import export_flowdiagram_json

    export_flowdiagram_json(
        output=output,
        duplicates_removed=duplicates_removed,
        screening_total=screening_total,
        screening_excluded=screening_excluded,
        eligibility_total=eligibility_total,
        eligibility_excluded=eligibility_excluded,
        included_studies=included_studies,
        cap_exclusions=cap_exclusions,
    )
    console.print(f"[green]Exported PRISMA flow-diagram JSON to {output}[/green]")
    console.print("[dim]Upload to https://estech.shinyapps.io/prisma_flowdiagram/[/dim]")


@honors_app.command("geo-cytokines")
def honors_geo_cytokines(
    matrix: Path = typer.Argument(..., help="GEO series matrix file (.txt or .txt.gz)"),
    annot: Path = typer.Argument(..., help="GEO platform annotation file (.annot or .annot.gz)"),
    genes: list[str] = typer.Option(["IL1B", "IL6", "TNF"], "--gene", "-g", help="Genes to summarise (can repeat)"),
    dataset: str | None = typer.Option(None, "--dataset", help="GEO accession selecting the sample-group rules (default: GSE55235 rules)"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Also write the table to this CSV file"),
):
    """Print the per-group cytokine expression table for a GEO dataset."""
    from mechanotransduction_workbench.honors.geo import (
        cytokine_table,
        group_rules_for_accession,
        table_to_csv,
        table_to_markdown,
    )

    if dataset:
        try:
            rules = group_rules_for_accession(dataset)
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)
        console.print(f"[bold]Dataset:[/bold] {dataset} (groups: {', '.join(rules)})")
        df = cytokine_table(matrix, annot, genes=genes, group_rules=rules)
    else:
        df = cytokine_table(matrix, annot, genes=genes)
    if df.empty:
        console.print("[red]No cytokine data produced[/red]")
        return
    console.print(table_to_markdown(df))
    if output:
        table_to_csv(df, output)
        console.print(f"\n[green]Table saved to {output}[/green]")


@honors_app.command("geo-cytokines-counts")
def honors_geo_cytokines_counts(
    counts: Path = typer.Argument(..., help="GEO supplementary count matrix file (.txt or .txt.gz), gene-symbol indexed"),
    genes: list[str] = typer.Option(["IL1B", "IL6", "TNF"], "--gene", "-g", help="Genes to summarise (can repeat)"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Also write the table to this CSV file"),
):
    """Print per-group cytokine means for an RNA-seq count matrix (e.g. GSE89408)."""
    from mechanotransduction_workbench.honors.geo import (
        cytokine_table_from_counts,
        table_to_csv,
        table_to_markdown,
    )

    try:
        df = cytokine_table_from_counts(counts, genes=genes)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)
    if df.empty:
        console.print("[red]No cytokine data produced[/red]")
        return
    console.print(table_to_markdown(df))
    if output:
        table_to_csv(df, output)
        console.print(f"\n[green]Table saved to {output}[/green]")


@honors_app.command("geo-panel")
def honors_geo_panel(
    matrix: Path = typer.Argument(..., help="GEO series matrix file (.txt or .txt.gz)"),
    annot: Path = typer.Argument(..., help="GEO platform annotation file (.annot or .annot.gz)"),
    dataset: str | None = typer.Option(None, "--dataset", help="GEO accession selecting the sample-group rules (default: GSE55235 rules)"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Also write the table to this CSV file"),
):
    """Print the mechanotransduction panel table (gene-level means) for a GEO dataset.

    Panel: IL1B, IL6, TNF plus PIEZO1, TRPV4, YAP1, WWTR1, PTGS2, NLRP3,
    CCL2, CXCL8. A gene with no probe on the platform (TRPV4 on GPL91)
    is absent from the table.
    """
    from mechanotransduction_workbench.honors.geo import (
        group_rules_for_accession,
        panel_table,
        table_to_csv,
        table_to_markdown,
    )

    if dataset:
        try:
            rules = group_rules_for_accession(dataset)
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)
        console.print(f"[bold]Dataset:[/bold] {dataset} (groups: {', '.join(rules)})")
        df = panel_table(matrix, annot, group_rules=rules)
    else:
        df = panel_table(matrix, annot)
    if df.empty:
        console.print("[red]No panel data produced[/red]")
        return
    console.print(table_to_markdown(df))
    if output:
        table_to_csv(df, output)
        console.print(f"\n[green]Table saved to {output}[/green]")


@honors_app.command("geo-panel-counts")
def honors_geo_panel_counts(
    counts: Path = typer.Argument(..., help="GEO supplementary count matrix file (.txt or .txt.gz), gene-symbol indexed"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Also write the table to this CSV file"),
):
    """Print the mechanotransduction panel table for an RNA-seq count matrix (e.g. GSE89408)."""
    from mechanotransduction_workbench.honors.geo import (
        panel_table_from_counts,
        table_to_csv,
        table_to_markdown,
    )

    try:
        df = panel_table_from_counts(counts)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)
    if df.empty:
        console.print("[red]No panel data produced[/red]")
        return
    console.print(table_to_markdown(df))
    if output:
        table_to_csv(df, output)
        console.print(f"\n[green]Table saved to {output}[/green]")


@honors_app.command("geo-panel-all")
def honors_geo_panel_all(
    output_dir: Path | None = typer.Option(None, "--output-dir", help="Also write one panel CSV per dataset into this directory"),
):
    """Print the mechanotransduction panel table for every wired GEO dataset.

    Series matrices and annotations come through the GEO cache
    (downloaded from NCBI FTP on first use). GSE89408 is run through
    its supplementary count matrix. GSE48780 is RA-only, so its table
    has no comparison columns; TRPV4 is absent from GSE1919 (no GPL91
    probe).
    """
    from mechanotransduction_workbench.honors.geo import (
        COUNTS_DATASETS,
        DATASETS,
        fetch_counts_matrix,
        fetch_platform_annotation,
        fetch_series_matrix,
        group_rules_for_accession,
        panel_table,
        panel_table_from_counts,
        table_to_csv,
        table_to_markdown,
    )

    for accession, info in DATASETS.items():
        console.print(f"\n[bold]{accession}[/bold] ({info['platform']}, {info['tissue']})")
        try:
            matrix = fetch_series_matrix(accession)
            annot = fetch_platform_annotation(info["platform"])
            df = panel_table(matrix, annot, group_rules=group_rules_for_accession(accession))
        except (RuntimeError, ValueError) as exc:
            console.print(f"[red]{accession}: {exc}[/red]")
            raise typer.Exit(code=1)
        if df.empty:
            console.print(f"[red]{accession}: no panel data produced[/red]")
            raise typer.Exit(code=1)
        console.print(table_to_markdown(df))
        if output_dir:
            table_to_csv(df, output_dir / f"{accession}_panel.csv")

    for accession, info in COUNTS_DATASETS.items():
        console.print(f"\n[bold]{accession}[/bold] ({info['platform']}, {info['type']}, {info['tissue']})")
        try:
            counts = fetch_counts_matrix(accession)
            df = panel_table_from_counts(counts)
        except (RuntimeError, ValueError) as exc:
            console.print(f"[red]{accession}: {exc}[/red]")
            raise typer.Exit(code=1)
        if df.empty:
            console.print(f"[red]{accession}: no panel data produced[/red]")
            raise typer.Exit(code=1)
        console.print(table_to_markdown(df))
        if output_dir:
            table_to_csv(df, output_dir / f"{accession}_panel.csv")

    if output_dir:
        console.print(f"\n[green]Panel CSVs saved to {output_dir}[/green]")


@honors_app.command("pathway-string")
def honors_pathway_string(
    genes: list[str] = typer.Argument(..., help="Gene symbols, e.g. IL1B IL6 TNF NFKB1"),
):
    """Fetch the STRING interaction network for a gene list."""
    from mechanotransduction_workbench.honors.pathways import string_network

    try:
        interactions = string_network(genes)
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    console.print(f"[green]{len(interactions)} interactions among {len(genes)} genes[/green]")
    table = Table(title="STRING Network (first 20)")
    table.add_column("A", style="cyan")
    table.add_column("B", style="cyan")
    table.add_column("Score", style="white")
    for row in interactions[:20]:
        table.add_row(
            row.get("preferredName_A", ""),
            row.get("preferredName_B", ""),
            row.get("score", ""),
        )
    console.print(table)


@honors_app.command("pathway-enrichr")
def honors_pathway_enrichr(
    genes: list[str] = typer.Argument(..., help="Gene symbols, e.g. IL1B IL6 TNF NFKB1"),
    library: str = typer.Option("KEGG_2021_Human", "--library", "-l", help="Enrichr gene-set library"),
    top: int = typer.Option(10, "--top", "-n", help="Number of top terms to show"),
):
    """Run Enrichr enrichment for a gene list and print the top terms."""
    from mechanotransduction_workbench.honors.pathways import enrich

    try:
        terms = enrich(genes, library=library, top=top)
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    table = Table(title=f"Enrichr: {library}")
    table.add_column("Term", style="cyan", max_width=50)
    table.add_column("P-value", style="white")
    table.add_column("Adj. P", style="white")
    table.add_column("Genes", style="yellow", max_width=40)
    for term in terms:
        table.add_row(
            term["term"],
            f"{term['p_value']:.2e}",
            f"{term['adjusted_p_value']:.2e}" if term["adjusted_p_value"] is not None else "n/a",
            ", ".join(term["genes"]),
        )
    console.print(table)


@honors_app.command("sources-seed")
def honors_sources_seed(
    store_path: Path = typer.Option(Path("data/honors/sources.json"), "--store", help="Sources store path"),
):
    """Load the verified honors bibliography (seed data) into the sources store."""
    from mechanotransduction_workbench.honors.sources import SourceStore, load_seed_sources

    store = SourceStore(store_path)
    loaded = load_seed_sources(store)
    console.print(f"[green]Seeded {loaded} new sources[/green] ({len(store.sources)} total in {store_path})")


@honors_app.command("sources-stats")
def honors_sources_stats(
    store_path: Path = typer.Option(Path("data/honors/sources.json"), "--store", help="Sources store path"),
):
    """Show bibliography progress against the contract requirements."""
    from mechanotransduction_workbench.honors.sources import SourceStore

    store = SourceStore(store_path)
    stats = store.stats()
    table = Table(title="Bibliography Progress")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")
    table.add_row("Total sources", str(stats["total"]))
    table.add_row("Peer-reviewed", str(stats["peer_reviewed"]))
    table.add_row("Peer-reviewed %", f"{stats['peer_reviewed_pct']:.1f}%")
    table.add_row("Non-peer-reviewed (preprints / abstracts)", str(stats["non_peer_reviewed"]))
    table.add_row("Non-peer-reviewed %", f"{stats['non_peer_reviewed_pct']:.1f}%")
    table.add_row("Meets >= 30 sources", "Yes" if stats["meets_30"] else "No")
    table.add_row("Meets >= 70% peer-reviewed", "Yes" if stats["meets_peer_reviewed"] else "No")
    table.add_row("RAVEN assessed", str(stats["raven_assessed"]))
    table.add_row("RAVEN pass", str(stats["raven_pass"]))
    table.add_row("RAVEN flagged", str(stats["raven_flagged"]))
    for module, count in sorted(stats.get("by_module", {}).items()):
        table.add_row(f"Module: {module}", str(count))
    console.print(table)
    for entry in stats["raven_flagged_sources"]:
        ident = entry["pmid"] or entry["doi"] or ""
        console.print(f"[yellow]Flagged:[/yellow] {entry['label']} {ident}".rstrip())
        for criterion, note in entry["flags"].items():
            console.print(f"  [bold]{criterion}[/bold]: {note}")


@honors_app.command("scaffold")
def honors_scaffold():
    """Print the APA paper scaffold (outline only)."""
    from mechanotransduction_workbench.honors.scaffold import scaffold_markdown

    console.print(scaffold_markdown())


@honors_app.command("checklist")
def honors_checklist(
    prisma_path: Path = typer.Option(Path("data/honors/prisma.json"), "--prisma-store", help="PRISMA store path"),
    sources_path: Path = typer.Option(Path("data/honors/sources.json"), "--sources-store", help="Sources store path"),
    cytokine_table_done: bool = typer.Option(False, "--geo", help="GEO cytokine table has been produced"),
    string_done: bool = typer.Option(False, "--string", help="STRING network has been retrieved"),
    enrichr_done: bool = typer.Option(False, "--enrichr", help="Enrichr enrichment has been retrieved"),
):
    """Print the honors contract checklist against the current stores."""
    from mechanotransduction_workbench.honors.checklist import contract_checklist
    from mechanotransduction_workbench.honors.prisma import PrismaStore
    from mechanotransduction_workbench.honors.sources import SourceStore

    prisma = PrismaStore(prisma_path)
    sources = SourceStore(sources_path)
    source_stats = sources.stats()
    state = {
        "sources_total": source_stats["total"],
        "peer_reviewed_pct": source_stats["peer_reviewed_pct"] if source_stats["total"] else None,
        "searches_recorded": len(prisma.searches),
        "screening_records": len(prisma.records),
        "flow_counts": prisma.flow_counts() if prisma.searches else None,
        "cytokine_table": cytokine_table_done,
        "string_network": string_done,
        "enrichr_enrichment": enrichr_done,
        "scaffold": True,
    }
    from mechanotransduction_workbench.honors.prisma import SEED_PATH as _SEED_PATH

    if _SEED_PATH.exists():
        import json as _json

        gap = _json.loads(_SEED_PATH.read_text()).get("gap_assessment")
        if gap:
            state["gap_assessment"] = gap
    items = contract_checklist(state)

    table = Table(title="BIOL-240 Honors Contract Checklist")
    table.add_column("Requirement", style="cyan", max_width=44)
    table.add_column("Artifact", style="yellow", max_width=36)
    table.add_column("Done", style="white")
    table.add_column("Detail", style="white", max_width=44)
    for item in items:
        table.add_row(
            item["requirement"],
            item["artifact"],
            "[green]Yes[/green]" if item["done"] else "[red]No[/red]",
            item["detail"],
        )
    console.print(table)


@honors_app.command("timeline")
def honors_timeline(
    today_str: str | None = typer.Option(None, "--today", help="Reference date (YYYY-MM-DD); default is today"),
):
    """Print the honors project lifespan timeline against the Dec 9 deadline."""
    from datetime import date

    from mechanotransduction_workbench.honors.timeline import (
        DEADLINE,
        days_to_deadline,
        project_timeline,
    )

    if today_str:
        try:
            today = date.fromisoformat(today_str)
        except ValueError:
            console.print(f"[red]Invalid --today date: {today_str!r} (expected YYYY-MM-DD)[/red]")
            raise typer.Exit(code=1)
    else:
        today = date.today()

    markers = {"done": "[green]✓[/green]", "today": "[yellow]●[/yellow]", "upcoming": "[dim]○[/dim]"}
    table = Table(title="BIOL-240 Honors Project Timeline")
    table.add_column("", style="white")
    table.add_column("Date", style="cyan")
    table.add_column("Milestone", style="white", max_width=40)
    table.add_column("Detail", style="white", max_width=56)
    for milestone in project_timeline(today):
        table.add_row(
            markers[milestone["status"]],
            milestone["date"].isoformat(),
            milestone["title"],
            milestone["detail"],
        )
    console.print(table)

    remaining = days_to_deadline(today)
    if remaining > 0:
        console.print(f"\n[bold]{remaining} days[/bold] until the deadline ({DEADLINE.isoformat()})")
    elif remaining == 0:
        console.print(f"\n[bold]Deadline is today[/bold] ({DEADLINE.isoformat()})")
    else:
        console.print(f"\n[bold]Deadline passed {-remaining} days ago[/bold] ({DEADLINE.isoformat()})")


@honors_app.command("physics")
def honors_physics():
    """Show the pressure dose ladder, physical constants, treatment probes and model predictions."""
    from mechanotransduction_workbench.honors.physics import (
        DETECTION_REQUIREMENT,
        MODEL_PREDICTIONS,
        PHYSICS_CONSTANTS,
        PIEZO1_EXPRESSION_CAVEAT,
        PIEZO1_EXPRESSION_EXPLANATIONS,
        TREATMENTS,
        dose_ladder_by_pressure,
        physics_summary,
    )

    summary = physics_summary()

    ladder = Table(title="Pressure Dose Ladder (stimulus vs inflammatory response)")
    ladder.add_column("Study", style="cyan", max_width=30)
    ladder.add_column("System", style="white", max_width=30)
    ladder.add_column("Pressure", style="white")
    ladder.add_column("Waveform", style="white", max_width=16)
    ladder.add_column("Outcome", style="white")
    ladder.add_column("Response", style="white", max_width=52)
    for entry in dose_ladder_by_pressure():
        pressure = f"{entry['pressure_kpa']:g} kPa" if entry["pressure_kpa"] is not None else "1-3 kPa"
        outcome = {"positive": "[green]positive[/green]", "null": "[yellow]null[/yellow]", "absent": "[red]absent[/red]"}[
            entry["outcome"]
        ]
        ladder.add_row(entry["study"], entry["system"], pressure, entry["waveform"], outcome, entry["response"])
    console.print(ladder)

    constants = Table(title="Measured Constants and Reference Ranges")
    constants.add_column("Quantity", style="cyan", max_width=44)
    constants.add_column("Value", style="white", max_width=22)
    constants.add_column("Detail", style="white", max_width=62)
    for entry in PHYSICS_CONSTANTS:
        value = entry["value"]
        # Range values are strings that already carry their unit
        text = f"{value:g} {entry['unit']}" if isinstance(value, float) else str(value)
        if entry.get("uncertainty") is not None:
            text = f"{text} ± {entry['uncertainty']:g}"
        constants.add_row(entry["name"], text, entry["detail"])
    console.print(constants)

    treatments = Table(title="Treatments as Pressure-Mechanism Probes")
    treatments.add_column("Intervention", style="cyan", max_width=36)
    treatments.add_column("n", style="white")
    treatments.add_column("Result", style="white", max_width=64)
    for entry in TREATMENTS:
        treatments.add_row(entry["intervention"], str(entry["n"]), entry["result"])
    console.print(treatments)

    predictions = Table(title="Model Predictions at 1-3 kPa (static / slow-ramp)")
    predictions.add_column("Model", style="cyan", max_width=32)
    predictions.add_column("Predicted fold-change", style="white", max_width=20)
    predictions.add_column("Readouts", style="white", max_width=26)
    predictions.add_column("Basis", style="white", max_width=56)
    for entry in MODEL_PREDICTIONS:
        if entry["fold_low"] == entry["fold_high"]:
            fold = f"{entry['fold_high']:.2f}"
        else:
            fold = f"{entry['fold_low']:.2f}-{entry['fold_high']:.2f}"
        predictions.add_row(entry["model"], fold, entry["readouts"], entry["detail"])
    console.print(predictions)

    console.print(
        f"\nLowest positive rung: [bold]{summary['lowest_positive_kpa']:g} kPa[/bold] "
        f"({summary['lowest_positive_study']}, cyclic); lowest synovial rung: "
        f"[bold]{summary['lowest_synovial_positive_kpa']:g} kPa[/bold]. "
        f"Weather-scale membrane tension sits ~{summary['tension_gap_orders']} orders of "
        f"magnitude below Piezo1 T50. Detecting the largest predicted effect "
        f"({summary['max_predicted_fold']:.2f}-fold IL6) needs "
        f"{DETECTION_REQUIREMENT['n_pairs_low']}-{DETECTION_REQUIREMENT['n_pairs_high']} "
        f"paired donors with ddPCR."
    )

    explanations = Table(title="Why Is PIEZO1 Flat-to-Lower in RA Bulk Synovium? Candidate Explanations")
    explanations.add_column("#", style="white")
    explanations.add_column("Explanation", style="cyan", max_width=30)
    explanations.add_column("Standing", style="white", max_width=30)
    explanations.add_column("Basis", style="white", max_width=64)
    for entry in PIEZO1_EXPRESSION_EXPLANATIONS:
        explanations.add_row(str(entry["rank"]), entry["explanation"], entry["standing"], entry["detail"])
    console.print(explanations)
    console.print(f"[dim]Caveat: {PIEZO1_EXPRESSION_CAVEAT}[/dim]")


@honors_app.command("atlas")
def honors_atlas():
    """Show the AMP single-cell atlas sensor read-outs (Phase 2 and Phase 1)."""
    from mechanotransduction_workbench.honors.atlas import (
        ATLAS_FINDINGS,
        ATLAS_GENES,
        PHASE1_ATLAS,
        PHASE2_ATLAS,
        atlas_summary,
    )

    summary = atlas_summary()

    phase2 = Table(title="AMP Phase 2 (Zhang 2023) - mean log2CPM / % expressing")
    phase2.add_column("Gene", style="cyan")
    phase2.add_column("Cluster", style="white")
    phase2.add_column("Mean", style="white")
    phase2.add_column("% expr.", style="white")
    phase2.add_column("Compartment % (stromal / myeloid)", style="white", max_width=30)
    for gene in ATLAS_GENES:
        record = PHASE2_ATLAS["genes"][gene]
        pct = record["pct_expressing"]
        compartment = f"{pct['stromal']:g} / {pct['myeloid']:g}"
        if record["clusters"]:
            for entry in record["clusters"]:
                mean = f"{entry['mean']:g}" if "mean" in entry else "-"
                if "pct" in entry:
                    pct_text = f"{entry['pct']:g}"
                elif "pct_range" in entry:
                    pct_text = f"{entry['pct_range'][0]:g}-{entry['pct_range'][1]:g}"
                else:
                    pct_text = "-"
                phase2.add_row(gene, entry["cluster"], mean, pct_text, compartment)
        else:
            phase2.add_row(gene, "(no cluster read-out)", "-", "-", compartment)
    console.print(phase2)
    console.print(
        f"[dim]{PHASE2_ATLAS['cells']:,}+ cells, {PHASE2_ATLAS['donors']} donors; "
        f"{PHASE2_ATLAS['source']}[/dim]"
    )

    phase1 = Table(title="AMP Phase 1 (Zhang 2019, SCP279, RA only) - fibroblast clusters, mean / % expressing")
    phase1.add_column("Gene", style="cyan")
    phase1.add_column("Cluster", style="white")
    phase1.add_column("Mean", style="white")
    phase1.add_column("% expr.", style="white")
    for gene in ATLAS_GENES:
        for entry in PHASE1_ATLAS["fibroblasts"][gene]:
            phase1.add_row(gene, entry["cluster"], f"{entry['mean']:g}", f"{entry['pct']:g}")
    console.print(phase1)
    mono = PHASE1_ATLAS["lineage_summaries"]["monocytes"]["PIEZO1"]
    console.print(
        f"[dim]Other lineages (maxima): monocyte PIEZO1 peaks at {mono['max_cluster']} "
        f"{mono['mean']:g} / {mono['pct']:g}; YAP1/WWTR1 approximately zero outside "
        f"fibroblasts; TRPV4 zero in B and T cells. {PHASE1_ATLAS['cells']:,} cells, RA only.[/dim]"
    )

    console.print("\n[bold]What the two phases say together[/bold]")
    for finding in ATLAS_FINDINGS:
        console.print(f"  - {finding}")
    console.print(
        f"\nPIEZO1 top clusters: Phase 2 {summary['phase2_piezo1_top_cluster']} "
        f"({summary['phase2_piezo1_top_pct']:g}% expressing); Phase 1 "
        f"{summary['phase1_piezo1_top_cluster']} ({summary['phase1_piezo1_top']['pct']:g}%)."
    )


@honors_app.command("pharmacology")
def honors_pharmacology():
    """Show the mechanosensor pharmacology table (Piezo1 / TRPV4 / YAP-TAZ compounds)."""
    from mechanotransduction_workbench.honors.physics import PHARMACOLOGY

    table = Table(title="Mechanosensor Pharmacology")
    table.add_column("Compound", style="cyan", max_width=16)
    table.add_column("Target", style="white", max_width=14)
    table.add_column("Action", style="white", max_width=40)
    table.add_column("Potency", style="white", max_width=34)
    table.add_column("Key evidence / limitation", style="white", max_width=56)
    for entry in PHARMACOLOGY:
        table.add_row(entry["compound"], entry["target"], entry["action"], entry["potency"], entry["detail"])
    console.print(table)


if __name__ == "__main__":
    app()
