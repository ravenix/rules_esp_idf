# Maintaining Detailed And Navigable Documentation

[Documentation index](README.md) · [Architecture principle](adr/0021-documentation-information-architecture.md)

## Choose The Canonical Owner

| Reader needs | Canonical owner | Preserve and cross-link |
|---|---|---|
| Why a boundary exists | ADR | Requirements, alternatives, failure behavior, identity/cache consequences and validation limits |
| How to declare or consume it | Build reference | Public labels, attributes, complete examples, prerequisites and diagnostics |
| What can be reused | Cache reference | Physical/semantic identities, complete inputs, invalidation and remaining costs |
| What a check proves | Testing guide | Commands, fixture declarations, executed matrix, counts, hashes and outstanding coverage |
| Whether an ESP-IDF integration is supported | [Feature support overview](reference/esp-idf-support.md) | Exact supported scope, partial/absent contracts, unqualified combinations, executed evidence and meaningful upstream examples |
| Where to start or find code | Index, migration and repository map | Task paths, public/private responsibilities and links to complete owners |

A canonical owner carries the full contract. An overview helps readers find it;
it never substitutes for the details. Preserve existing qualifiers and expand
implicit connections. Reconcile deliberate behavior changes with the affected
ADR, reference, examples and evidence. Keep development history in commits.

Review complete code fences, commands, qualifiers, examples and duplicate
requirements against the parent change. Retain each still-valid detail with its
canonical owner and verify changed links in their destination context. Permanent
tests check the current public API, supported entry URLs, links and navigation;
they do not freeze prose or depend on an earlier source revision. Content
retention requires semantic review, not a word count or an automatically refreshed
text snapshot.

## Write Useful Entry Pages

Introduce the current subject and give the reader enough context to choose a
path. Group build topics around setup, project inputs and publication; group
cache topics around the layer being investigated; group tests by the claim they
can establish. Use the structure that fits the subject rather than copying one
index template across all three.

Describe each destination's purpose. A link label plus a short explanation is
usually enough. Avoid tables that repeat the same text in two columns and long
runs of headings whose only body is "read the complete section". An index should
orient the reader while the linked pages retain the complete contract. Do not
narrate a reorganization or add a navigation section about displaced material.

Preserve established deep links as explicit HTML anchors next to the relevant
current entry when its heading is no longer needed. They are URL support, not a
second visible outline. Point new cross-references directly to the detailed
section. The documentation checks validate heading and explicit anchors as well
as current API and navigation contracts; URL stability does not require keeping
an artificial heading tree.

## Split Without Losing Information

1. Inventory existing sections, commands, examples, tables, failure cases and
   evidence limits before moving material. Keep the comparison with the parent
   change in review notes outside the distributed source tree.
2. Group by reader task and responsibility. Keep necessary qualifications beside
   their mechanism; use related links for other complete topics.
3. Move entire detailed sections. Preserve code fences byte-for-byte, command
   working directories and the distinction between declared and executed checks.
4. Rebase relative source/document links. Keep established file/section URLs
   usable with headings or explicit anchors at the relevant current entry; link
   directly to the canonical section without adding a compatibility appendix.
5. Give each new page context, a return path and related reading. New direct links
   should reach the canonical page instead of requiring a detour through an index.
6. Compare the complete before/after content and canonical owners. Explain each
   deliberate contract correction in the commit; never accept missing detail by
   refreshing an expected text snapshot. Keep review reports outside source control.

No universal line limit replaces editorial judgment. Separate independent concerns
when a page becomes hard to locate or maintain; do not fragment a tightly coupled
contract into unexplained snippets.

## Add A Diagram When Complexity Requires It

Review the explanation in reading order before adding a visual:

1. Name the reader's question. For example: why does a shared-header edit affect
   more units than a source-body edit, or why can TEE configuration consume the
   application's table without waiting for application compilation?
2. Identify what the prose, code or table leaves difficult to reconstruct. Several
   interacting paths, feedback or easily confused ownership can justify Mermaid.
   A long page, a technical topic, a list of dependencies or a simple sequence
   does not establish that need on its own.
3. Introduce the inputs and terms, then place the visual beside the paragraph
   answering that question. Use a short contextual lead-in instead of a generic
   page-level diagram heading. Keep it out of navigation sections.
4. Check whether a canonical diagram already answers it. Link to that explanation
   rather than adding the same model to the ADR, reference, test guide and example.
5. Read the section again without the visual. If removing it leaves the
   relationship equally clear, remove it. Preserve all technical prose and examples.

Use a flowchart for interacting dependencies/ownership, a sequence diagram for
nontrivial invocation/refresh ordering, or a state diagram for genuine lifecycle
transitions. A compact list or table is often clearer for simple steps or mappings.

Label every diagram's scope and edge meaning in surrounding text. Distinguish
physical repositories from semantic snapshots, real actions from logical groups,
analysis from execution, operator inputs from firmware inputs, and evidence from
claims it does not establish. Split a dense model into linked views. Quote
flowchart labels, use explicit textual labels instead of color-only meaning, and
avoid experimental syntax or renderer-specific plugins.

There is no diagram count, page inventory or uniform placement requirement.
Necessity and placement require reader-oriented review, separately from syntax
checks. Keep every detailed requirement, exclusion, example and table alongside
or at its linked canonical owner. Review arrows against the implementation when
either text or code changes.
The [Mermaid syntax reference](https://mermaid.js.org/intro/syntax-reference.html)
and [parser API](https://mermaid.js.org/config/usage.html) explain syntax checking;
parser success is separate from semantic accuracy and readable layout.

## Validation Commands

The documentation Bazel targets and supported entry-URL contract live under
`tests/documentation/`; the test guide records their commands, optional selected
Mermaid tools and executed results. Keep parser provisioning outside SDK runtimes
and productive action inputs. Do not commit generated SVGs, temporary tooling,
resolved package locks or reports.

Run API/navigation/link/anchor checks, review content retention, parse Mermaid,
review diagram meaning, build
the API/release archive and check the extracted documentation independently.
Ordinary documentation checks are part of the small suite. SDK or hardware checks
remain separate and require a change to the corresponding contract and permission.

Run the ordinary contracts with:

```sh
bazel test //tests/documentation:esp_idf_documentation_test
```

For actual Mermaid grammar validation, explicitly select a Node executable and
installed Mermaid/DOM modules in a separate validation directory:

```sh
bazel test //tests/documentation:esp_idf_mermaid_test \
  --test_arg=--node=/absolute/tooling/node/bin/node \
  --test_arg=--mermaid-module=/absolute/tooling/node_modules/mermaid/dist/mermaid.esm.mjs \
  --test_arg=--dom-module=/absolute/tooling/node_modules/jsdom/lib/api.js \
  --nocache_test_results
```

The manual local test does not acquire tooling. Record the selected versions;
external validation tools are not Bazel-declared SDK inputs, so force test-result
execution for that check. The ordinary contracts remain tool-independent and
cacheable. Neither mode changes productive action policy or firmware cache keys.
