"""Five-layer policy dataclasses for RepresentationPolicy.

Layered definition (aligned with
docs/*/internal/representation_policy_layers.md):

    1. Semantic Invariants (must never be violated):
       - hierarchy_continuity: heading_path must propagate across
         chunks
       - structural_block_complete: structural blocks (code,
         tables) must never be cut apart
       - discourse_locality: discourse units (paragraphs, list
         items) must not be split across chunks

    2. Representation Policies (how semantic units are organized):
       - boundary_preference: prefer splitting at discourse
         boundaries
       - integrity_rules: which structures must stay intact
       - context_propagation: selective semantic propagation
         (replaces blind overlap)
       - semantic_density: based on discourse-unit count, not token
         count

    3. Runtime Packaging (split out of SemanticDensity):
       - size_soft_limit / size_hard_limit / chunk_size / overlap
       - coarse: structure-first context packs (independent of base
         packaging)
       These are packaging constraints (embedding window / retrieval
       latency / model context); they must not define representation
       truth, only constrain representation deployment.

    4. Runtime Scale Policy (huge files are a runtime concern,
       not a chunking strategy):
       - evaluation_weighting: per-document weighting / capped
         contribution
       - representation_scaling: lazy expansion / folded
         visualization
       - density_adaptation: section-level / windowed hierarchy
       - benchmark_tagging: separate taxonomy for huge/stress/stream

    5. Optimization Config (runtime behavior):
       - quality_feedback / retry_policy / online_adjustment

The facade class RepresentationPolicy (assembling these layers and
running the apply loop) lives in
provendoc.core.strategies.representation_policy.
"""

from dataclasses import dataclass, field
from typing import List, Literal, Optional

# Legal values for boundary primary / context propagation mode
# (for config-layer validation and narrowing).
BoundaryPrimary = Literal[
    "discourse_unit", "heading_boundary", "structural_block", "token_limit",
]
ContextPropagationMode = Literal["none", "selective", "heading_only", "full"]


# ======================================
# 1. Semantic Invariants
# ======================================

@dataclass
class SemanticInvariants:
    """Semantic relations that must never be broken."""

    hierarchy_continuity: bool = True
    """heading_path must propagate across chunks.
    If chunk A belongs to "## Section 1", chunk B must also carry
    that context, unless chunk B explicitly belongs to another
    heading.
    """

    structural_block_complete: bool = True
    """Structural blocks (code blocks, tables, blockquotes) must
    stay intact. Never cut inside a code block; never separate a
    table's header row from its body rows.
    """

    discourse_locality: bool = True
    """Discourse units (paragraphs, list items, definition-example
    pairs) must not be split across chunks. A paragraph should
    appear complete in one chunk.
    """

    # extensible: more invariants may be added here
    # cross_reference_preservation: bool = True
    # footnote_locality: bool = True


# ======================================
# 2. Representation Policies (slimmed)
# ======================================

@dataclass
class BoundaryPreference:
    """Boundary preference — where chunks are split."""

    primary: BoundaryPrimary = "discourse_unit"
    """Preferred split location:
    - discourse_unit: discourse-unit boundary (paragraphs, list
      items)
    - heading_boundary: between headings
    - structural_block: structural-block boundary (code blocks,
      tables)
    - token_limit: token limit (fallback)
    """

    fallback_chain: List[str] = field(default_factory=lambda: [
        "heading_boundary",
        "structural_block",
        "token_limit",
    ])
    """Fallback chain when the preferred boundary is not viable."""

    use_structural_relations: bool = True
    """Whether to invoke StructuralSemanticsAnalyzer to build merge
    constraints.

    When False, _build_merge_constraints returns an empty dict
    directly — used by the "mechanical baseline" policies (no
    structural semantic relations, pure token-limit splitting),
    forming a clear contrast with the semantic policies.
    """

    merge_short_sibling_sections: bool = False
    """Whether to merge adjacent short sibling sections under the
    same parent path after initial section chunking.

    Only applies to heading_boundary policies. It keeps each
    section's heading and heading_path, merely dropping the
    mechanical rule that a short section must own a whole chunk; it
    never crosses parent paths, never exceeds the soft limit, and
    does not change the default policy's behavior.
    """

    short_section_ratio: float = 0.30
    """Short-section eligibility threshold, as a fraction of
    size_soft_limit (default 30%)."""


@dataclass
class IntegrityRules:
    """Integrity rules — which structures must stay intact."""

    code_blocks: bool = True
    """Fenced code blocks must stay complete."""

    tables: bool = True
    """Tables must stay complete (header + at least one data row)."""

    blockquotes: bool = True
    """Blockquotes must stay complete."""

    list_groups: bool = True
    """List groups must stay complete (all items of one list)."""


@dataclass
class ContextPropagation:
    """Context propagation — controls the semantic link between
    adjacent chunks."""

    mode: ContextPropagationMode = "selective"
    """Propagation mode:
    - none: no propagation, each chunk stands alone
    - selective: selective propagation (heading_path + the last
      sentence of the previous paragraph)
    - heading_only: propagate heading_path only
    - full: full propagation (like traditional overlap, but
      semantic-aware)
    """

    overlap_size: int = 0
    """Text overlap size between adjacent chunks (in characters).

    Semantics: the last N characters of the current chunk are
    copied to the head of the next chunk, keeping retrieval
    semantics unbroken across chunks.

    Defaults to 0 (no overlap). When mode = "full", 50–200 is
    recommended. The field has no effect under mode = "none" /
    "heading_only" / "selective".
    """

    heading_depth: int = 3
    """Maximum depth of propagated headings (h1, h2, h3)."""

    semantic_dependency_locality: bool = True
    """Propagate semantic dependency locality information (e.g. the
    previous paragraph's topic)."""


@dataclass
class SemanticDensity:
    """Semantic density — a purely semantic concept, no token
    constraints.

    size_soft_limit / size_hard_limit moved to
    RuntimePackagingPolicy. Only structural-semantics-based density
    targets remain here.
    """

    discourse_unit_target: int = 5
    """Target discourse-unit count (paragraphs, list items, etc.)."""

    paragraph_target: int = 3
    """Target paragraph count."""


# ======================================
# 3. Runtime Packaging (extracted from SemanticDensity + deprecated fields)
# ======================================

@dataclass
class CoarseGranularityPolicy:
    """Standalone policy for coarse context packs; does not reuse
    the base packaging limits.

    Structure boundaries are the primary constraint; length
    relative to the whole document only supplies soft targets, and
    the absolute cap applies only when a degrading split becomes
    necessary. This object stays pure policy-layer configuration;
    concrete splitter settings are converted in the representation
    layer as needed, keeping base/coarse length semantics from
    bleeding into each other.
    """

    strategy: Literal["structure_adaptive"] = "structure_adaptive"
    relative_target_ratio: float = 0.35
    min_target_chars: int = 800
    max_target_chars: int = 6000
    hard_max_chars: int = 9000
    short_document_chars: int = 1200
    short_section_chars: int = 300
    merge_same_level: bool = True
    merge_deeper_level: bool = True
    cohesion_threshold: float = 0.0
    cohesion_topic_weight: float = 0.50
    cohesion_boundary_weight: float = 0.35
    cohesion_turbulence_weight: float = 0.15


@dataclass
class FineGranularityPolicy:
    """Standalone policy configuration for the fine layer
    (parent-child retrieval arm).

    Per granularity_redefinition_spec_v1 the fine layer owns
    chunk_size / overlap; v2 semantics: fine is the child arm —
    every prose base unit yields fine children (sentence-window
    splits for over-budget units, a single whole-text child for
    in-budget units) so downstream retrieval can index fine and
    resolve context on base. This object stays pure policy-layer
    configuration; concrete splitter settings are converted by
    FineGrainedConfig.from_policy.

    Two configured modes: mode="adaptive" (default arm: sentence-
    count budget × document P75 prose-sentence length, clamped to a
    [clamp_low_ratio×, clamp_high_ratio×] band around the anchor)
    and mode="fixed" (control arm: one corpus-wide anchor).

    All constants are rough external estimates with no calibration
    on this project; tuning requires a separate preregistration.
    """

    mode: Literal["adaptive", "fixed"] = "adaptive"
    anchor_chars: int = 512
    """Global anchor (chunk_size of the fixed arm; center of the
    clamp band for the adaptive arm)."""
    sentence_budget: int = 3
    """Sentence-count budget N of the adaptive arm:
    chunk_size_doc = clamp(N × P75 prose-sentence length)."""
    clamp_low_ratio: float = 0.25
    clamp_high_ratio: float = 0.75
    overlap_window_chars: int = 220
    """Absolute cap of the overlap search window W;
    W = min(220, ratio × chunk_size)."""
    overlap_window_ratio: float = 0.5
    overlap_ratio: float = 0.18
    """Overlap ratio for the three ratio bands / four raw_chars
    tiers (common convention)."""
    ratio_band_ratio: float = 0.5
    """Half-width of the three-tier tolerance band: the overlap
    target L admits [0.5L, 1.5L]."""
    min_fine_chars: int = 30
    """Minimum character count of a fine-grained chunk (fragment
    merge threshold, carried over from the old value)."""


@dataclass
class RuntimePackagingPolicy:
    """Runtime Packaging Layer — token/size constraints.

    These parameters do not define representation truth, only
    constrain representation deployment. Embedding window /
    retrieval latency / model context always exist, but they are
    packaging constraints, not semantic primitives.

    Former SemanticDensity.size_soft_limit / size_hard_limit moved
    here. Former RepresentationPolicy.chunk_size / overlap /
    orphan_threshold moved here.
    """

    size_soft_limit: int = 500
    """Soft limit — a merge constraint, not a target value (not a
    target). While the current chunk's character count is below
    this value, no split is triggered and later paragraphs keep
    merging; it never requires a chunk to reach this size, it only
    forbids splitting below the threshold. The actual base-layer
    chunk size is determined by paragraph atoms (the median sits
    well below this value) — that is the design itself, not a
    parameter mismatch.
    """

    size_hard_limit: int = 800
    """Hard limit — the maximum allowed chunk size (max).
    Exceeding it forces a split even without a semantic boundary.
    Structural blocks (code blocks etc.) may stay intact as an
    exception.
    """

    # --- backward-compatible legacy fields ---
    chunk_size: Optional[int] = None
    """Compatibility field: when explicitly set, it takes priority
    over size_hard_limit (see the priority semantics in
    get_effective_chunk_size)."""

    overlap: Optional[int] = None
    """Legacy compatibility layer: when explicitly set, it takes
    priority over context_propagation.overlap_size. New code
    should set context_propagation.overlap_size directly.
    """

    orphan_threshold: int = 120
    """Fragment merge threshold (an active runtime parameter: both
    the representation-layer merge logic and the quality
    evaluation size metric read this value)."""

    @classmethod
    def from_chunk_size(cls, chunk_size: int) -> "RuntimePackagingPolicy":
        """Create a packaging policy from a legacy chunk_size
        (approximate mapping)."""
        return cls(
            size_soft_limit=int(chunk_size * 0.6),
            size_hard_limit=chunk_size,
        )

    def get_effective_chunk_size(self) -> int:
        """Return the effective chunk_size cap (the hard limit).

        Used for oversized-paragraph checks and the maximum
        threshold of forced flushes. Legacy compatibility: if
        chunk_size is explicitly set, use it directly.
        """
        if self.chunk_size is not None:
            return self.chunk_size
        return self.size_hard_limit

    def get_min_chunk_size(self) -> int:
        """Return the minimum target chunk size (the soft limit).

        While the current chunk is below this value, no split is
        triggered; keep merging.
        """
        return self.size_soft_limit

    def get_effective_overlap(self, context_propagation=None) -> int:
        """Return the effective overlap size (in characters).

        Priority:
            1. packaging.overlap (when the legacy field is set)
            2. context_propagation.overlap_size (new field)
            3. 0 (no overlap by default)

        Args:
            context_propagation: a ContextPropagation instance, used
                to read overlap_size.
        """
        if self.overlap is not None:
            return self.overlap
        if context_propagation is not None:
            return context_propagation.overlap_size
        return 0


# ======================================
# 4. Runtime Scale Policy (huge files / runtime scale)
# ======================================

@dataclass
class ScoreObservation:
    """One score observation for a single document.

    unit_count is used to compute weights under the per_chunk /
    capped modes; tags are used for stratified benchmark statistics
    (normal / huge / stress).
    """

    score: Optional[float]
    unit_count: int = 1
    tags: List[str] = field(default_factory=lambda: ["normal"])
    label: str = ""


@dataclass
class EvaluationWeighting:
    """Per-document weighting for quality / benchmark aggregation.

    The problem is not "the file is large" but "statistical meaning
    is polluted by huge files". A 10MB file producing 200
    low-quality chunks can drag the whole benchmark down.
    """

    mode: Literal["per_chunk", "per_document", "capped", "percentile"] = "per_document"
    """Aggregation mode:
    - per_chunk: weighted by chunk count (legacy behavior,
      polluted by huge files)
    - per_document: each document contributes equally
    - capped: each document's contribution is capped at
      max_contribution
    - percentile: take the percentile_aggregation quantile
    """

    max_contribution_per_document: float = 0.05
    """Under capped mode, the maximum contribution share of a single
    document (5%)."""

    percentile_aggregation: int = 50
    """Under percentile mode, which quantile to take (50 =
    median)."""

    def aggregate(self, observations: List["ScoreObservation"]) -> Optional[float]:
        """Aggregate per-document observations under the current
        mode.

        Args:
            observations: one ScoreObservation per document (score +
                unit_count).

        Returns:
            The aggregated score; None when there is no valid
            observation.
        """
        obs = [
            (o.score, o.unit_count)
            for o in observations
            if o.score is not None
        ]
        if not obs:
            return None

        if self.mode == "per_chunk":
            # legacy behavior: weighted by unit count — huge files
            # dominate the statistics
            total_units = sum(max(unit_count, 1) for _, unit_count in obs)
            if total_units <= 0:
                return None
            return (
                sum(score * max(unit_count, 1) for score, unit_count in obs)
                / total_units
            )

        if self.mode == "percentile":
            scores = sorted(score for score, _ in obs)
            if len(scores) == 1:
                return scores[0]
            pos = (len(scores) - 1) * (self.percentile_aggregation / 100.0)
            low = int(pos)
            high = min(low + 1, len(scores) - 1)
            frac = pos - low
            return scores[low] * (1 - frac) + scores[high] * frac

        if self.mode == "capped":
            # each document's weight is capped at
            # max_contribution_per_document of the total weight
            n = len(obs)
            cap = self.max_contribution_per_document
            raw = [max(unit_count, 1) for _, unit_count in obs]
            total = sum(raw)
            weights = [min(r / total, cap) for r in raw] if total > 0 else [1.0 / n] * n
            wsum = sum(weights)
            if wsum <= 0:
                return sum(score for score, _ in obs) / n
            return (
                sum(score * w for (score, _), w in zip(obs, weights)) / wsum
            )

        # per_document (default): each document weighs equally
        return sum(score for score, _ in obs) / len(obs)


@dataclass
class RepresentationScaling:
    """Runtime representation scaling for large documents.

    Huge files should not fully expand all representation units,
    otherwise the UI would blow up.
    """

    lazy_expansion: bool = True
    """Whether to expand lazily (load unit details on demand)."""

    max_units_per_section: int = 50
    """Sections exceeding this count are folded into a summary
    level."""

    folded_visualization: bool = True
    """Folded visualization (show only the top level plus nodes
    marked as having children)."""

    sampled_preview: bool = True
    """Sampled preview (show only the first N units as a
    preview)."""

    preview_sample_size: int = 10
    """Number of units in the sampled preview."""

    def should_sample(
        self, benchmark_tags: List[str], unit_count: int,
    ) -> bool:
        """Whether this file needs a sampled preview."""
        if not self.sampled_preview:
            return False
        if {"huge", "stress"} & set(benchmark_tags or ["normal"]):
            return True
        return unit_count > self.max_units_per_section

    def sample_preview(self, items: list) -> tuple:
        """Sample uniformly, returning (sampled_items,
        metadata_dict).

        metadata contains total / sample_size / sampled /
        sample_indices, consumed by the serialization and reporting
        ends.
        """
        total = len(items)
        if total <= self.preview_sample_size:
            return items, {
                "sampled": False,
                "total": total,
                "sample_size": total,
            }
        step = total / self.preview_sample_size
        indices = [int(i * step) for i in range(self.preview_sample_size)]
        sampled = [items[i] for i in indices]
        return sampled, {
            "sampled": True,
            "total": total,
            "sample_size": len(sampled),
            "sample_indices": indices,
        }


@dataclass
class DensityAdaptation:
    """Semantic density adaptation for low-density documents.

    Log dumps / giant plain text are naturally unsuited to
    fine-grained representation.
    """

    mode: Literal["fine", "section_level", "windowed", "sampled"] = "fine"
    """Density mode:
    - fine: fine-grained (default, normal narrative)
    - section_level: organized at section level
    - windowed: sliding-window hierarchy
    - sampled: sampled locality
    """

    section_level_threshold_lines: int = 5000
    """Automatically switch to section_level above this line
    count."""

    window_size_lines: int = 500
    """Window size of windowed mode (in lines)."""

    auto_detect: bool = True
    """Whether to auto-detect low-density documents and switch
    modes."""

    def detect_mode(self, line_count: int) -> str:
        """Auto-detect the density mode from the line count."""
        if not self.auto_detect:
            return self.mode
        if line_count >= self.section_level_threshold_lines:
            return "section_level"
        return "fine"

    def should_downscale(self, line_count: int) -> bool:
        """Whether quality / failure evaluation needs downgraded
        sampling."""
        return self.detect_mode(line_count) != "fine"


@dataclass
class BenchmarkTagging:
    """Benchmark taxonomy tagging for huge/stress/stream files.

    Huge files get their own benchmark taxonomy instead of being
    counted together with the normal narrative corpus.
    """

    tags: List[str] = field(default_factory=lambda: ["normal"])
    """Benchmark tags of the current document."""

    huge_file_threshold_bytes: int = 5_000_000
    """Files above this byte count are automatically tagged
    huge."""

    stress_file_threshold_units: int = 500
    """Files above this unit count are automatically tagged
    stress."""

    auto_tag: bool = True
    """Whether to tag automatically."""

    def classify(self, file_size_bytes: int, unit_count: int) -> List[str]:
        """Classify automatically from file size and unit count."""
        result = ["normal"]
        if file_size_bytes >= self.huge_file_threshold_bytes:
            result.append("huge")
        if unit_count >= self.stress_file_threshold_units:
            result.append("stress")
        return result


@dataclass
class RuntimeScalePolicy:
    """Runtime Scale Policy — huge files are a runtime concern, not
    a chunking strategy.

    Four sub-policies:
    1. evaluation_weighting: evaluation weighting (prevents
       benchmark skew)
    2. representation_scaling: representation scaling (prevents UI
       blowup)
    3. density_adaptation: density adaptation (prevents fine-grained
       explosion on low-density documents)
    4. benchmark_tagging: benchmark taxonomy (prevents statistical
       pollution)
    """

    evaluation_weighting: EvaluationWeighting = field(default_factory=EvaluationWeighting)
    representation_scaling: RepresentationScaling = field(default_factory=RepresentationScaling)
    density_adaptation: DensityAdaptation = field(default_factory=DensityAdaptation)
    benchmark_tagging: BenchmarkTagging = field(default_factory=BenchmarkTagging)

    def aggregate_scores(self, observations: List[ScoreObservation]) -> dict:
        """Aggregate scores, stratified by benchmark tag.

        Returns:
            {
              "overall": float | None,      # total score aggregated per the weighting mode
              "mode": str,                  # the aggregation mode used
              "by_tag": {tag: {"value": float, "count": int}},
              "excluded_from_normal": int,  # documents excluded by huge/stress tags
              "normal_only": float | None,  # aggregate over normal documents only
            }
        """
        weighting = self.evaluation_weighting
        overall = weighting.aggregate(observations)

        by_tag: dict = {}
        all_tags = {t for o in observations for t in (o.tags or ["normal"])}
        for tag in sorted(all_tags):
            subset = [o for o in observations if tag in (o.tags or ["normal"])]
            value = weighting.aggregate(subset)
            if value is not None:
                by_tag[tag] = {"value": round(value, 4), "count": len(subset)}

        normal_subset = [
            o for o in observations
            if not ({"huge", "stress"} & set(o.tags or ["normal"]))
        ]
        normal_only = weighting.aggregate(normal_subset)

        return {
            "overall": round(overall, 4) if overall is not None else None,
            "mode": weighting.mode,
            "by_tag": by_tag,
            "excluded_from_normal": len(observations) - len(normal_subset),
            "normal_only": round(normal_only, 4) if normal_only is not None else None,
        }


# ======================================
# 5. Optimization Config
# ======================================

@dataclass
class OptimizationConfig:
    """Runtime optimization configuration."""

    quality_feedback: bool = True
    """Whether to enable quality-feedback adjustment."""

    retry_on_invariant_violation: bool = True
    """Whether to retry when a Semantic Invariant is violated."""

    online_adjustment: bool = False
    """Whether to enable online parameter adjustment
    (experimental)."""

    max_retry: int = 3
    """Maximum retry count."""
