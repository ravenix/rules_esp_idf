# ADR 0014: Standalone Maintenance And Validation

## Status

Accepted. Defines extraction readiness, documentation requirements and validation
boundaries. Agent command permissions are defined in the scoped AGENTS.md.

## Repository Ownership

Keep engineering decisions, build/cache references, agent instructions, examples,
fixtures, release packaging and GitHub workflows within this repository. Workflows
use repository-root paths and become active when this module is a repository root.
An embedding application owns its own consumer CI, not the rules' internal workflow.
Each migration example is a complete independent project with its own MODULE,
Bazel settings and SDK-owned capability declarations. Distribution validation copies only
one project and selects the packaged rules with an archive override, without
parent/sibling sources. The ordinary module graph selects rules_python 2.5.0 through Bazel Central Registry,
including its version patch. No copied Python source override is required. Module
dependency selection remains separate from SDK runtime initialization. Each example explicitly aliases the existing SDK source
repository through the public SDK extension. No second upstream source archive
is fetched or included in the rules distribution. Normal build targets are not
manual; expensive integration tests and operator entrypoints remain explicit.
Project-local Bazel settings declare the fixed chip for direct configuration
targets. Root validation selects named suites; root-wide target patterns exclude
independent example projects.

No documentation/test may require another application's source tree, protocols,
credentials, device identifiers or repository history to understand current rules.

Public documentation explains supported consumers, private implementation boundaries,
configuration/tool APIs and compatibility limits. A public export needed by repository
machinery does not implicitly become a consumer API. Keep examples, tests and release
consumers on supported public interfaces where they test that boundary.

## Decision Documentation

ADRs are architecture contracts: retain rationale, exact requirements, exclusions,
rejected alternatives, error behavior, ownership, cache boundaries, identity/path consequences
and validation limits. A short summary is not a substitute.

Write each decision as a complete current contract. When mechanisms change,
reconcile every previous ownership, ordering, input, failure, cache and validation
requirement with the implemented design. Preserve still-valid requirements and
state changed guarantees explicitly; do not replace detailed decisions with summaries
or append a chronology of intermediate implementations.
Review semantic consistency when changing an ADR, and update affected API references,
examples and explanatory paragraphs together.

Current references and ADRs describe implemented contracts and actual limits.
Implementation plans, rollout checklists and candidate public interfaces belong
in conversation or issue/PR planning, not the current reference. An unsupported
feature is documented by its present status and scope; a possible future API is
not part of that contract. Development alternatives remain available in Git.

Keep validation claims scoped to the measured fixture, revision and method. Action
counts are not universal budgets. Query-only evidence does not establish native
execution, and normalized comparison does not establish raw key equality.

## Tests And Fixtures

All permanent tests/probes/support code live under tests and have bazel test entry
points. Runtime units reuse the module-declared 3.10 and 3.12 interpreters; other
Python rule tests use 3.12, the explicit standalone default. Fixed development
packages use a module-specific pip.parse hub for both declared minors, with
reviewed wheel hashes covering both ABIs. SDK compatibility
versions, bootstrap binding, root dependency source selection and a consuming
root's ordinary Python default remain separate contracts. Separate direct units,
Starlark analysis suites, fake-archive repository tests and explicit real-SDK/network
integration tests. A unit-only validation uses direct Python invocations with
declared package versions already available; it does not run nested Bazel tests.
The aggregate Bazel unit suite can provision SDK runtimes through its dependencies.
Static parsing is not Bazel analysis, and fixture definitions are not executed
cache evidence. [Testing](../testing/overview.md#current-validation-scope) records completed
unit/analysis, repository/distribution and real-SDK scenarios separately, including
the selected release, lifecycle and measured cache behavior. An executed subset
does not establish the full supported SDK/chip/worker matrix. Network-capable test
harnesses may fetch in their isolated nested Bazel processes; inner productive
image actions retain `block-network`.
The Linux network regression uses a host-interface TCP listener, verifies external
reachability, builds through ordinary and template actions with no external access,
and removes each mnemonic's restriction separately as a positive control. The child
compiler/archive driver probes the same boundary. No public Internet endpoint is
needed for the probes; initial Bazel dependency provisioning still needs access.
The explicit real-SDK network fixture poisons imported CMake file(DOWNLOAD) and
execute_process/Python separately, requires a successful isolated image build,
and then runs individual reachable controls with Configure's policy removed and
transport caches disabled. Its first and unchanged native builds preserve the
ordinary SDK smoke/cache assertions. Use declared runfiles, pinned test dependencies and
isolated mutable workspaces/output bases. Never mutate a consumer checkout/shared SDK
extraction. Restore source mutations even on failure and keep reports out of source
control. Generic ordinary/generated libraries and optional components replace
application-specific regressions. Shared graph parsing/mutation code has one owner.

Automatic initialization follows [ADR 0001](0001-independent-rules-module.md).
Its consumer regression starts with `bazel build` in an empty output base and
empty repository/action caches, requires an actual generated artifact and repeats
the build unchanged and after restart. Its runtime uses the public standard Python
action binding, complete launcher/runfiles and snapshot inputs. Synthetic SDKs have
distinct explicit identities for provenance rejection. It runs no preparatory query, fetch,
bootstrap or lock-generation command. Inspection-only tests retain their own
purpose and do not establish this first-build contract.

Agents may execute bazel build/test and wrappers plus query/cquery/aquery. bazel run,
flashing and hardware access require explicit task authorization. Scoped AGENTS.md
defines the operational policy.

## Feature Support Qualification

The [ESP-IDF support overview](../reference/esp-idf-support.md) is the canonical
entry for implemented build integrations, partial/rejected workflows, absent
adapters and qualification limits. Public references own exact behavior and ADRs
own rationale; the overview links to those contracts and their executed evidence
instead of duplicating their complete instructions. SDK examples identify the
upstream feature; an example link alone does not establish that it was migrated
or executed with these rules.

Before promoting a build integration to supported, execute a representative
native SDK case that checks the requested configuration, real output semantics,
relevant errors and affected edit/return/cache boundary. Add missing validation
first. Record the SDK, chip, CMake lifecycle, worker, cache initialization and
artifact demand in the testing topic, with a reproducible Bazel entry point.
Unit/analysis tests remain the correct evidence for pure declarations and parser
contracts; they do not establish native SDK workflow support. A passing rejection
test establishes the documented failure, never a successful native workflow.
Host signing interoperability does not qualify every native security profile.

Do not infer universal SDK/chip/host compatibility from a catalog entry or one
successful combination. Keep implemented but unqualified combinations distinct
from workflows with a known unsupported contract. Device boot, driver/protocol
behavior, OTA deployment, eFuse provisioning and remote-worker acceptance require
their own matching evidence and authorization. Source/runtime/input-definition
changes require reassessing affected claims; documentation-only edits do not
invalidate measured production execution. Retain the current limitations while
adding evidence, and keep logs, reports and temporary keys out of Git.

## Independent Example Validation

The real example suite builds separate project copies against the release archive,
retains first/unchanged execution logs and image hashes, and checks registration
symbols/resources plus disabled implementation exclusion. Its explicit cache flag
marks warm archive reuse; it is not an empty-download result. Small HTTP fixtures
separately establish cross-project download reuse and contents-cache replay after
producer deletion. Existing source-edit/return/clean-output execution probes retain
their distinct responsibility; example builds alone do not replace them.

## Evidence Levels

Report repository reuse, model bytes, configured variants, artifact-reachable actions,
raw keys/paths/arguments/input DAGs, normalized comparisons, executed cache hits and
output hashes separately. aquery omits input contents; equal keys do not prove hits.
Action templates expose individual compiler/archive execution after a plan tree
is produced. Bazel 9.3.1 aquery omits these templates and their expanded children;
execution logs/profiles establish actual actions, inputs and cache hits.
Header candidate sets remain conservative. A compiler depfile alone does not prune
those sets or justify an undeclared read.
Unused analyzed targets are not automatically artifact-reachable work.

Executed replay tests must record actual spawn/cache evidence and byte-identical
restored image. Identify permitted non-cacheable launcher preparation separately;
do not claim every spawn was cached. First-query setup and repeated edits remain
visible. Local disk-cache results make no remote-transport/cross-worker claim.
Network probes establish only the tested local sandbox boundary. Do not infer
isolation from `--repository_disable_download`, poisoned registry methods, tags,
policy presence or a globally disconnected host. Require reachable positive controls
and actual expanded-action execution. Remote enforcement, native platform and
hardware acceptance need matching runners/services/devices and authorization.

## Distribution Validation

Release archives include module metadata, public overlays/rules, private implementation,
documentation, tests/fixtures/examples, agent instructions,
workflows and registry templates. Exclude generated outputs, locks, reports and secrets.
Consume the packaged archive from a separate workspace without the original checkout,
query/build public interfaces and run the extracted small suite. Build API docs and
check local documentation links.

Source packaging and label names can change repository/analysis/action identities.
Keep that distinct from steady-state guarantees and preserve hashes/serialization,
complete watches and compiler/worker/operator contracts. Follow
[Testing](../testing.md) and the
[cache reference](../reference/esp-idf-cache-audit.md) for executable checks and
limitations. Keep generated validation reports outside source control.
