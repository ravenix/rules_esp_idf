# ADR 0021: Lossless Documentation And Complexity-Driven Visualizations

## Status

Accepted. Extends ADR 0014's detailed current-contract requirements with a
navigable information architecture and visual explanations selected for concrete
reader needs. Operational authoring requirements also live in AGENTS.md.

## Context And Ownership

Build, cache and testing references cover interdependent MODULE acquisition,
BUILD configuration, selected workers, individual artifacts, operator isolation
and several evidence levels. A long sequential document hides where a specific
contract lives. Condensing it would lose the rationale and qualifications needed
to implement these boundaries safely. Additional security and TEE capabilities
make that loss particularly costly.

The module owns its documentation, diagrams, examples, validation fixtures and
release packaging. Consumers need no embedding repository to understand them.
Documentation refactoring changes organization and explanation; it does not
change SDK selection, execution semantics, canonical serialization, cache inputs,
interpreter/ABI/libc isolation, network policy or operator authorization.

## Decision

Use task-oriented entry points leading to canonical thematic reference pages.
A page has one coherent responsibility, necessary context, a return path and
related contracts. Split a page when independent tasks, mechanisms or evidence
levels obscure that responsibility; line count alone is not a deletion budget.
Keep sufficiently detailed sections together when their qualifications are needed
for understanding. Multi-page subjects retain an overview and explicit reading
paths. Generated API schema documentation remains complementary to authored
contracts and examples.

Preserve every still-valid requirement, rationale, rejected alternative,
exclusion, failure condition, example, command, table, ordering rule, identity/path
consequence and measured validation limit. Move complete material and repair
relative links. Add explanation where relationships were previously implicit.
Summaries, navigation tables and diagrams supplement this detail. Deliberate
technical corrections must identify the changed contract and rationale; they
must not be hidden as editorial shortening or an automatically refreshed text snapshot.

ADRs explain decisions and alternatives. References specify supported public
contracts and mechanism boundaries. Testing documentation distinguishes commands,
fixture declarations, executed results and outstanding coverage. Link these roles
instead of maintaining divergent copies of their normative detail. Reconcile
changes across their canonical owners as one current account; development history
stays in Git.

Entry pages explain their subject as it is implemented now. Group links by the
reader's work or the mechanism being investigated, and describe what each linked
page helps resolve. A short introduction establishes scope and the distinctions
needed to choose a topic. Do not duplicate link labels in a table, reproduce the
entire detailed heading tree as link-only sections, or explain how the documentation
was reorganized. Restructuring history belongs in Git, not the reader's navigation.

Keep established file/section URLs usable. When a detailed section has its own
page, an explicit HTML anchor beside its relevant current overview entry can
preserve the URL without keeping an empty heading or visible compatibility
appendix. New links lead directly to the canonical detail. Link validation checks
both heading-derived and explicit anchors; examples of anchor markup inside code
are not actual destinations. Moving material must also preserve relative
source/code links and command working-directory assumptions. Distribute every
page with the module.

## Visual Explanation Rule

Use Mermaid when the reader must reconstruct a nontrivial relationship and a
visual makes it materially easier to understand than the nearby prose, example
or table alone. The author must identify the concrete reader question: which
input changes which actions, where independent owners meet, why a feedback loop
terminates, or which security boundary an artifact crosses. Multiple interacting
paths, feedback and subtle ownership are reasons to consider a diagram. A topic
being technical, long, security-related or about caching is not sufficient.

Place the diagram in the subsection answering that question, after its concepts
have been introduced and beside the paragraph that needs it. Integrate it into
the explanation; do not prepend a standard "relationship model" to every page or
append an unrelated summary graphic. Choose the most useful point in the reading
sequence rather than a fixed position. One canonical model may cover closely
related explanations; other pages link to it instead of repeating it.

Use prose for simple ordering, lists for steps, and tables for mappings or
comparisons. Navigation indexes and straightforward command sequences normally
need no diagram. Remove a visual that merely restates them, duplicates a model,
or makes the reader decode more than it explains. This is a qualitative review
of each explanation, not a target diagram count or a mandatory diagram per page.
When a relationship needs a visual explanation under this test, include it and
retain every technical detail in the accompanying text.

Choose flowcharts for dependencies/ownership, sequence diagrams for ordering and
refresh protocols, and state diagrams for genuine lifecycle transitions. Label
what edges mean: data dependency, selection, invocation, reading relationship or
evidence. Show inputs, outputs, relevant boundaries, failure branches and limits.
A logical grouping must not look like a real Bazel action or target. Distinguish
required ordering from independent work and build artifacts from operator actions.
Never imply hidden acquisition, an undeclared input, a new target label, hardware
access or a cache guarantee the implementation does not provide.

Use several focused diagrams when one becomes dense. State what is simplified
and link to the detailed model. Preserve exact prose, examples and tables; a
visual can omit detail only because the adjacent complete contract still contains
it. Use conservative Mermaid syntax, quoted flowchart labels and text labels
that remain understandable without color. Maintain diagrams with their prose in
the same change. A successful parser validates syntax, not architectural truth.

## Validation And Alternatives

Documentation tests check the current public API inventory, supported entry
URLs, local file/section links, navigation and existing Mermaid block structure.
They impose no page-level diagram inventory or coverage quota. Necessity and
placement are editorial judgments; tests cannot establish them. Review complete content against the parent change, retaining still-valid
requirements, code examples and their canonical owners. Explain intentional
contract changes in commits. Historical source revisions, content fingerprints,
line numbers and relocation maps are review aids rather than permanent distributed
fixtures. The maintained URL contract lists supported public entry points; it
contains no former document contents. Negative cases exercise missing API entries,
unreachable topics, removed supported anchors, broken links and malformed fences. An explicit optional test runs the real Mermaid parser with selected
validation tools. Keep these tools outside productive SDK/runtime dependencies.

Run the small suites and documentation checks appropriate to a change. Validate
API generation, release packaging and documentation from an independently
extracted archive. Retain reports outside source control. Native SDK, cache,
remote-worker and hardware claims continue to require their own measured evidence;
a documentation-only change does not justify inventing fresh native measurements.

Keeping monolithic references with only a longer table of contents leaves topic
ownership obscure. Replacing them with short summaries loses binding detail.
Copying the full contract into many pages creates conflicting maintenance owners.
Diagrams alone hide exclusions and error behavior. Mandatory diagrams for trivial
facts create noise. The chosen design combines canonical detailed pages, stable
entry points, proportional visuals and independent syntax/content/semantic checks.

See the [authoring guide](../documentation.md), [ADR 0014](0014-standalone-maintenance-and-validation.md),
[documentation index](../README.md) and [testing entry point](../testing.md).
