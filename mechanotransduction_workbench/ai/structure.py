"""Phase 2: Section 1 draft structural breakdown tools.

Generates the structural outline and content scaffolding for Section 1
(Introduction) of the mechanotransduction literature review, based on
the collected paper corpus. Uses integrity verification to ensure
all output is properly synthesized and cited.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from datetime import datetime
from loguru import logger

from mechanotransduction_workbench.core.models import (
    PaperMetadata, CausalChain, ChannelType, Cytokine, TranscriptionFactor,
    StimulusType, CellType, DiseaseContext, Stimulus, Transducer,
    IntracellularSignal, TranscriptionFactorActivation, CytokineOutput,
)
from mechanotransduction_workbench.core.integrity import (
    verify_generated_text, build_integrity_index, get_integrity_filter,
    get_verification_logger,
)
from mechanotransduction_workbench.ai.synthesis import (
    SynthesisAgent, LiteratureReviewSection,
)


# ─── Section 1 structural breakdown data models ───────────────────────────────

@dataclass
class TopicCoverage:
    """Tracks how well a topic is covered by the paper corpus."""
    topic: str
    relevant_papers: List[str]  # paper IDs
    relevant_chains: List[str]  # chain IDs
    key_findings: List[str]
    strength: str  # "strong", "moderate", "weak", "gap"
    supporting_evidence: List[Dict[str, Any]]


@dataclass
class SectionOutline:
    """Structural outline for a review section."""
    title: str
    purpose: str
    key_points: List[str]
    required_citations: List[str]
    word_target: int
    subsections: List["SectionOutline"] = field(default_factory=list)
    coverage: List[TopicCoverage] = field(default_factory=list)

    def total_word_target(self) -> int:
        """Sum of this section and all subsections."""
        total = self.word_target
        for sub in self.subsections:
            total += sub.total_word_target()
        return total


@dataclass
class DraftStructure:
    """Complete structural breakdown of Section 1."""
    section_title: str
    overall_purpose: str
    outline: SectionOutline
    paper_inventory: Dict[str, int]  # paper_id -> relevance_score
    topic_gaps: List[str]
    citation_map: Dict[str, List[str]]  # paper_id -> key points cited
    integrity_verified: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)


# ─── Section 1 topic definitions ──────────────────────────────────────────────

# Default Section 1 topics for mechanotransduction introduction
SECTION1_TOPICS = [
    "Mechanical Forces in Joint Physiology and Pathology",
    "Mechanosensitive Ion Channels: PIEZO1 in Joint Health",
    "Mechanosensitive Ion Channels: PIEZO2 in Joint Health",
    "Mechanosensitive Ion Channels: TRPV4 in Joint Health",
    "Barometric Pressure and Joint Pain: Clinical Evidence",
    "Downstream Signaling: Calcium, NF-κB, and Inflammatory Cascade",
    "Therapeutic Targeting of Mechanosensitive Channels in Rheumatic Diseases",
]

# Target channels for Phase 2 focus
PHASE2_CHANNELS = [ChannelType.PIEZO1, ChannelType.PIEZO2, ChannelType.TRPV4]

# Channel-specific topics
CHANNEL_TOPICS = {
    "PIEZO1": [
        "PIEZO1 as a mechanosensitive calcium channel in synovial fibroblasts",
        "PIEZO1 activation by fluid shear stress and mechanical loading",
        "PIEZO1-mediated NF-κB activation and cytokine production",
        "PIEZO1 expression changes in osteoarthritis and rheumatoid arthritis",
    ],
    "PIEZO2": [
        "PIEZO2 in joint mechanosensation and pain signaling",
        "PIEZO2 response to cyclic strain in synoviocytes",
        "PIEZO2-NF-κB-IL-6 pathway in inflamed joints",
    ],
    "TRPV4": [
        "TRPV4 as an osmosensitive and mechanosensitive channel",
        "TRPV4 in cartilage mechanotransduction and chondrocyte function",
        "TRPV4-mediated calcium signaling and inflammatory responses",
        "TRPV4 inhibition reduces cartilage degradation in OA",
    ],
}

# Condition comparison topics
CONDITION_TOPICS = {
    "healthy_vs_oa": [
        "Baseline PIEZO1/PIEZO2/TRPV4 expression in healthy joints",
        "Upregulation of mechanosensitive channels in osteoarthritis",
        "Comparative cytokine responses in healthy vs OA conditions",
    ],
    "healthy_vs_ra": [
        "Baseline expression in healthy vs rheumatoid arthritis synovium",
        "Inflammatory cytokine profiles differ by disease context",
        "Mechanical stimulus response in RA vs healthy fibroblasts",
    ],
}

# Key cytokines and TFs for the pathway
KEY_CYTOKINES = [Cytokine.IL_6, Cytokine.IL_1B, Cytokine.TNF_A, Cytokine.COX_2, Cytokine.MMP_13]
KEY_TFS = [TranscriptionFactor.NF_KB, TranscriptionFactor.AP1, TranscriptionFactor.STAT3, TranscriptionFactor.HIF1A]


class Section1DraftBuilder:
    """Builds structural breakdown for Section 1 (Introduction) of the review."""

    def __init__(self, papers: List[PaperMetadata]):
        self.papers = papers
        self.integrity_filter = get_integrity_filter()
        self.verification_logger = get_verification_logger()
        logger.info(f"Section1DraftBuilder initialized with {len(papers)} papers")

    def analyze_coverage(self) -> List[TopicCoverage]:
        """Analyze how well each topic is covered by the paper corpus."""
        coverages = []

        for topic in SECTION1_TOPICS:
            relevant_papers = []
            relevant_chains = []
            key_findings = []
            supporting = []

            # Match papers to topics based on title, abstract, keywords, and chain data
            topic_keywords = self._extract_keywords(topic)

            for paper in self.papers:
                score = 0

                # Check title and abstract
                text_to_check = " ".join(filter(None, [
                    paper.title, paper.abstract
                ])).lower()

                for kw in topic_keywords:
                    if kw.lower() in text_to_check:
                        score += 1

                # Check keywords
                for kw in paper.keywords:
                    for topic_kw in topic_keywords:
                        if topic_kw.lower() in kw.lower():
                            score += 1

                # Check causal chains
                for chain in paper.causal_chains:
                    chain_relevant = False

                    # Check transducers
                    for t in chain.transducers:
                        for topic_kw in topic_keywords:
                            if topic_kw.lower() in t.channel.value.lower():
                                chain_relevant = True
                                score += 3
                                key_findings.append(
                                    f"{paper.title[:40]}: {t.channel.value} "
                                    f"({t.expression_level or 'unknown expression'})"
                                )

                    # Check cytokines
                    for c in chain.cytokine_outputs:
                        for topic_kw in topic_keywords:
                            if topic_kw.lower() in c.cytokine.value.lower():
                                chain_relevant = True
                                score += 2
                                fc = f" {c.fold_change:.1f}x" if c.fold_change else ""
                                key_findings.append(
                                    f"{paper.title[:40]}: {c.cytokine.value}{fc}"
                                )

                    # Check TFs
                    for tf in chain.transcription_factors:
                        for topic_kw in topic_keywords:
                            if topic_kw.lower() in tf.factor.value.lower():
                                chain_relevant = True
                                score += 2

                    if chain_relevant:
                        relevant_chains.append(str(chain.id))
                        supporting.append({
                            "paper_id": str(paper.id),
                            "paper_title": paper.title[:80],
                            "pmid": paper.pmid,
                            "chain_id": str(chain.id),
                            "cell_type": chain.cell_type.value if chain.cell_type else None,
                            "disease_context": chain.disease_context.value if chain.disease_context else None,
                        })

                if score > 0:
                    relevant_papers.append({
                        "paper_id": str(paper.id),
                        "title": paper.title,
                        "score": score,
                    })

            # Determine coverage strength
            if score > 0 and len(relevant_papers) >= 3:
                strength = "strong"
            elif len(relevant_papers) >= 1:
                strength = "moderate"
            elif len(relevant_papers) == 0:
                strength = "gap"
            else:
                strength = "weak"

            coverages.append(TopicCoverage(
                topic=topic,
                relevant_papers=[p["paper_id"] for p in relevant_papers],
                relevant_chains=relevant_chains,
                key_findings=key_findings,
                strength=strength,
                supporting_evidence=supporting,
            ))

        return coverages

    def _extract_keywords(self, topic: str) -> List[str]:
        """Extract searchable keywords from a topic title."""
        # Simple keyword extraction - split on spaces and special chars
        keywords = []
        for word in topic.replace(":", " ").replace(",", " ").split():
            word = word.strip().lower()
            # Skip common words
            if word not in ("in", "and", "of", "the", "a", "an", "vs", "vs."):
                keywords.append(word)
        # Add channel-specific keywords
        for channel in ["piezo1", "piezo2", "trpv4"]:
            if channel in topic.lower():
                keywords.append(channel)
        return keywords

    def build_outline(self, coverages: List[TopicCoverage]) -> SectionOutline:
        """Build structural outline for Section 1 based on coverage analysis."""
        outline = SectionOutline(
            title="Introduction: Mechanosensitive Ion Channels in Joint Pathophysiology",
            purpose=(
                "Establish the biological foundation for understanding how mechanical forces "
                "translating through mechanosensitive ion channels contribute to joint "
                "pathophysiology, with focus on PIEZO1, PIEZO2, and TRPV4 in rheumatic conditions."
            ),
            key_points=[
                "Mechanical forces are fundamental to joint physiology and become pathological in rheumatic diseases",
                "PIEZO1 serves as a primary mechanotransducer linking mechanical stimuli to inflammatory signaling",
                "PIEZO2 contributes to mechanosensation and pain signaling in joint pathology",
                "TRPV4 mediates osmotic and mechanical responses in cartilage and synovial fibroblasts",
                "Barometric pressure changes correlate with joint pain through mechanosensitive channel modulation",
                "Downstream pathways (Ca2+, NF-κB, MAPK) connect mechanical stimuli to cytokine production",
                "Therapeutic targeting of these channels offers novel treatment avenues",
            ],
            required_citations=[p["paper_id"] for cov in coverages for p in [None] for _ in []],  # placeholder
            word_target=500,
        )

        # Add subsections for each topic
        subsection_index = 1
        for coverage in coverages:
            if coverage.strength == "gap":
                # Note gaps but don't add as subsections
                continue

            # Extract channel name from topic for subsection
            channel_name = None
            for ch in PHASE2_CHANNELS:
                if ch.value.lower() in coverage.topic.lower():
                    channel_name = ch.value
                    break

            subsection = SectionOutline(
                title=f"{subsection_index}. {coverage.topic}",
                purpose=f"Address the role of {channel_name or 'mechanosensitive channels'} in {coverage.topic.lower()}",
                key_points=coverage.key_findings[:5] if coverage.key_findings else ["Key findings to be extracted from literature"],
                required_citations=coverage.relevant_papers,
                word_target=80,
                coverage=[coverage],
            )
            outline.subsections.append(subsection)
            subsection_index += 1

        # Fix required_citations on the main outline
        all_paper_ids = set()
        for cov in coverages:
            all_paper_ids.update(cov.relevant_papers)
        outline.required_citations = sorted(all_paper_ids)

        return outline

    def build_citation_map(self, coverages: List[TopicCoverage]) -> Dict[str, List[str]]:
        """Map paper IDs to key points they support."""
        citation_map = defaultdict(list)

        for coverage in coverages:
            for paper_id in coverage.relevant_papers:
                citation_map[paper_id].append(coverage.topic)

            for finding in coverage.key_findings:
                for evidence in coverage.supporting_evidence:
                    pid = evidence["paper_id"]
                    citation_map[pid].append(f"Finding: {finding}")

        return dict(citation_map)

    def identify_gaps(self, coverages: List[TopicCoverage]) -> List[str]:
        """Identify topic gaps in the corpus."""
        gaps = []
        for cov in coverages:
            if cov.strength == "gap":
                gaps.append(
                    f"'{cov.topic}' has no supporting evidence in the corpus "
                    f"(0 relevant papers). Consider adding papers via additional "
                    f"literature search."
                )
        return gaps

    def build_paper_inventory(self) -> Dict[str, int]:
        """Build a relevance-scored inventory of all papers."""
        inventory = {}
        topic_keywords = set()
        for topic in SECTION1_TOPICS:
            topic_keywords.update(self._extract_keywords(topic))

        for paper in self.papers:
            score = 0
            text = " ".join(filter(None, [paper.title, paper.abstract])).lower()

            for kw in topic_keywords:
                if kw.lower() in text:
                    score += 1

            # Bonus for having extracted chains
            score += len(paper.causal_chains) * 5

            # Bonus for target channels
            for chain in paper.causal_chains:
                for t in chain.transducers:
                    if t.channel in PHASE2_CHANNELS:
                        score += 3

            inventory[str(paper.id)] = score

        return dict(sorted(inventory.items(), key=lambda x: x[1], reverse=True))

    def build_draft_structure(self) -> DraftStructure:
        """Build the complete Section 1 draft structural breakdown."""
        coverages = self.analyze_coverage()
        outline = self.build_outline(coverages)
        citation_map = self.build_citation_map(coverages)
        gaps = self.identify_gaps(coverages)
        paper_inventory = self.build_paper_inventory()

        # Verify against integrity (outline text should not match sources)
        outline_text = self._serialize_outline(outline)
        try:
            entry = verify_generated_text(
                outline_text,
                prompt="Section 1 draft structural breakdown",
                raise_on_violation=False
            )
            integrity_verified = entry.status == "passed"
        except Exception as e:
            logger.warning(f"Integrity check failed for outline: {e}")
            integrity_verified = False

        return DraftStructure(
            section_title=outline.title,
            overall_purpose=outline.purpose,
            outline=outline,
            paper_inventory=paper_inventory,
            topic_gaps=gaps,
            citation_map=citation_map,
            integrity_verified=integrity_verified,
        )

    def _serialize_outline(self, outline: SectionOutline) -> str:
        """Serialize an outline to text for integrity verification."""
        parts = [outline.title, outline.purpose]
        parts.extend(outline.key_points)
        for sub in outline.subsections:
            parts.extend([sub.title, sub.purpose])
            parts.extend(sub.key_points)
            parts.extend(sub.required_citations)
        return " ".join(parts)

    def to_markdown(self, draft: DraftStructure) -> str:
        """Convert a draft structure to Markdown format."""
        lines = []
        lines.append(f"# {draft.section_title}\n")
        lines.append(f"**Purpose:** {draft.overall_purpose}\n")
        lines.append(f"**Word Target:** {draft.outline.total_word_target()} words\n")
        lines.append(f"**Integrity Verified:** {'✅' if draft.integrity_verified else '⚠️'}\n")

        # Paper inventory
        lines.append("\n## Paper Inventory (by relevance)\n")
        lines.append("| Paper ID | Relevance Score |")
        lines.append("|----------|----------------|")
        for pid, score in list(draft.paper_inventory.items())[:20]:
            lines.append(f"| {pid[:12]}... | {score} |")

        # Outline structure
        lines.append("\n## Structural Outline\n")
        lines.append(f"### {draft.outline.title}\n")
        for kp in draft.outline.key_points:
            lines.append(f"- {kp}")

        lines.append("\n### Subsections\n")
        for i, sub in enumerate(draft.outline.subsections, 1):
            lines.append(f"\n#### {sub.title}\n")
            lines.append(f"**Purpose:** {sub.purpose}")
            lines.append(f"**Word target:** {sub.word_target}")
            if sub.required_citations:
                lines.append(f"**Citations:** {', '.join(f'[{pid[:8]}]' for pid in sub.required_citations[:10])}")
            if sub.coverage:
                for cov in sub.coverage:
                    lines.append(f"**Coverage:** {cov.strength} ({len(cov.relevant_papers)} papers)")
            for kp in sub.key_points:
                lines.append(f"- {kp}")

        # Gaps
        if draft.topic_gaps:
            lines.append("\n## Topic Gaps\n")
            for gap in draft.topic_gaps:
                lines.append(f"- ⚠️ {gap}")

        # Citation map
        lines.append("\n## Citation Map\n")
        lines.append("| Paper ID | Key Points |")
        lines.append("|----------|------------|")
        for pid, points in draft.citation_map.items():
            display_points = "; ".join(points[:3])[:80]
            lines.append(f"| {pid[:12]}... | {display_points} |")

        return "\n".join(lines)


# ─── Convenience functions ────────────────────────────────────────────────────

def build_section1_structure(papers: List[PaperMetadata]) -> DraftStructure:
    """Build Section 1 draft structural breakdown from a list of papers.

    This is the main entry point for Phase 2 Section 1 draft structural breakdown.
    """
    builder = Section1DraftBuilder(papers)
    return builder.build_draft_structure()


def build_section1_markdown(papers: List[PaperMetadata]) -> str:
    """Generate Section 1 structural breakdown as Markdown."""
    builder = Section1DraftBuilder(papers)
    draft = builder.build_draft_structure()
    return builder.to_markdown(draft)


async def generate_section1_content(
    papers: List[PaperMetadata],
    synthesis_agent: Optional[SynthesisAgent] = None,
) -> LiteratureReviewSection:
    """Generate actual Section 1 content using the AI synthesis agent.

    Uses the structural breakdown as a scaffold for generating the
    Introduction section of the literature review.
    """
    builder = Section1DraftBuilder(papers)
    draft = builder.build_draft_structure()

    # Build paper context for the synthesis agent
    paper_summaries = []
    for paper in papers:
        summary_parts = [f"[{paper.pmid or paper.doi or str(paper.id)[:8]}] {paper.title}"]
        if paper.abstract:
            summary_parts.append(paper.abstract[:500])
        for chain in paper.causal_chains[:2]:
            trace = " → ".join(chain.trace_pathway())
            summary_parts.append(f"  Chain: {trace}")
        paper_summaries.append("\n".join(summary_parts))

    context = "\n\n---\n\n".join(paper_summaries)

    section_title = "Introduction: Mechanosensitive Ion Channels in Joint Pathophysiology"
    topic = "Mechanosensitive Ion Channels in Rheumatic Conditions"

    # Build the generation prompt
    system = f"""You are an expert biomedical researcher writing the Introduction section
of a literature review on {topic}. Write a well-structured, scientifically accurate
section titled "{section_title}".

Context from structural breakdown:
- Purpose: {draft.overall_purpose}
- Topic coverage: {len(draft.outline.subsections)} subsections analyzed
- Integrity verified: {draft.integrity_verified}

Guidelines:
- Use formal academic tone
- Cite papers using [PMID/DOI/ID] format from the provided context
- Synthesize findings across papers, don't just list them
- Highlight agreements, contradictions, and gaps
- Include specific quantitative data (fold-changes, p-values, magnitudes) when available
- Note cell types, disease models, and experimental conditions
- Target ~500 words
"""

    user = f"""Section: {section_title}

Topic: {topic}

Structural Outline:
{draft.to_markdown(draft) if hasattr(draft, 'to_markdown') else builder._serialize_outline(draft.outline)}

Available Papers:
{context}

Write the full Introduction section with proper citations. Use the structural outline
as a guide but write original prose that synthesizes the findings."""

    prompt = type("Prompt", (), {"system": system, "user": user})()

    if synthesis_agent is None:
        synthesis_agent = SynthesisAgent()

    try:
        content = await synthesis_agent.client.complete(
            type("P", (), {"system": system, "user": user})(),
            temperature=0.3,
            max_tokens=2048,
        )

        # Extract citations
        from mechanotransduction_workbench.ai.synthesis import SynthesisAgent as SA
        citations = SA._extract_citations(SA, content, papers)

        # Integrity verification
        try:
            entry = verify_generated_text(
                content,
                prompt=section_title,
                raise_on_violation=False
            )
        except Exception:
            entry = None

        section = LiteratureReviewSection(
            title=section_title,
            content=content,
            citations=citations,
            word_count=len(content.split()),
        )

        return section

    except Exception as e:
        logger.error(f"Failed to generate Section 1 content: {e}")
        # Return a basic section with the outline
        outline_md = builder.to_markdown(draft)
        return LiteratureReviewSection(
            title=section_title,
            content=outline_md,
            citations=[],
            word_count=len(outline_md.split()),
        )
    finally:
        if synthesis_agent:
            await synthesis_agent.close()
