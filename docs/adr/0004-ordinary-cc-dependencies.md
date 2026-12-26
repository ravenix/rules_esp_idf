# ADR 0004: Native Components And Ordinary C/C++ Dependencies

## Status

Accepted. Ordinary libraries participate through an explicit source/static-input
bridge; image translation units and archives are individual template-expanded
actions owned by the selected image.

## Ownership And Provider Boundary

`esp_idf_component.hdrs` accepts files and filegroups. Its public `deps` and component-local
`local_deps` accept native
components/resources/groups, SDK name descriptors, CMake imports, manifest descriptors and
ordinary CcInfo dependencies. A source-collecting aspect follows ordinary `deps`
and exposes declarations, source/header Files and public compile contexts through
`EspIdfDeclarationInfo`. Header-only/empty components remain valid graph nodes.

`esp_idf_dependency_group` groups deps without sources, local_deps, an SDK/chip binding
or an archive. Its optional kconfig_conditions are execution-time predicates on the
resolved configuration; an empty list is unconditional. A matching group exposes
its members' public interfaces and preserves each member's private edges. A false
group contributes neither active dependencies nor interfaces. Analysis still
collects every declared candidate and its Files. An independent active path can
select the same member. Conditions use the bounded, typed expression contract in
[ADR 0006](0006-configuration-and-metadata.md). The consuming component chooses deps or local_deps; a group has no
own translation unit that could consume a private interface. Nested groups carry
imports/manifests/resources/conditions and ordinary CcInfo declarations through the
same provider graph. Groups never change member object/archive identities.

A component adds its source declaration and exported interface. An image
collects roots and checks declaration conflicts without producing an empty root
archive. Configurations own roots needing manifests or CMake imports; image
additions cannot expand the already-configured catalog/manifest set. Explicit SDK
edges stay on the ESP declaration graph: CcInfo alone carries no SDK selection.
Mixed SDK name descriptors and incompatible image/layout provenance fail.

Resolution separates compilation, exported interface and transitive link behavior.
Compilation uses the owning node's local settings plus inherited public settings.
Local defines do not leak to consumers. Public includes, quote/system includes,
defines and declared SDK interfaces propagate through components and active
dependency groups. Original private manifest requirements affect the owner and transitive link closure,
without becoming its exported SDK interface. Native `local_deps` follow
the same rule: their public interface is visible while compiling the owner, but
not exported by that owner. `local_includes` and local defines never leak.
Local dependencies consume their dependencies' public interfaces, not their local
settings. An additional public path still exports its interface.
A manifest attached through `local_deps` keeps all of its requirements local to
the owner, including requirements the manifest marks public. Original manifest
public/private scopes remain unchanged; this is the outer native edge boundary.
All public/local edges participate in graph, SDK, Kconfig and manifest checks.

A local dependency supplies its public compilation interface to its owner and
remains linked, while the owner's consumer sees only the exported interface.
Solid arrows carry compilation settings; dashed arrows carry archive/link
participation. An additional public path can still export the private dependency's
interface, as described above.

```mermaid
flowchart LR
  X["Private dependency"] -->|"local_deps: public interface"| A["Owner compilation"]
  Y["Public dependency"] -->|"deps: public interface"| A
  Y -->|"re-export"| E["Owner exported interface"]
  H["Owner public headers/includes/defines"] --> E
  E --> B["Consumer compilation"]
  X -.->|"archive"| L["Owning image link"]
  Y -.->|"archive"| L
  A -.->|"owner objects"| L
```

The providing package owns generation, source/header membership, include roots,
bindings, runtime dependencies and ABI defines. Consume complete public upstream
libraries, not helper targets or another package's generated implementation files.
Shared rules recognize no protocols or generated-file formats. Bindings, runtime
and consumers participating in an ABI must agree on ABI-affecting definitions.

## Native Files And Logical Include Directories

The native API separates `srcs` (translation units and internal additional Files),
`hdrs` (public Files), `includes` (public directories) and `local_includes` (local
directories). Header membership exports no implicit parent directory; include
strings collect no Files. Explicit File lists and logical directory strings form
the source/interface contract. Filegroups may supply
multiple original/generated Files. Header-only and empty nodes remain valid.

Starlark shares one case-sensitive translation-unit classifier between native
components and the cc_library source adapter: `.c`, `.cc`, `.cpp`, `.cxx`, `.s`,
`.S`. Other srcs are textual/additional inputs; hdrs never compile independently,
including public Files with source-like extensions. Unknown extensions never
fall back to C. Runtime planning rejects unsupported translation units and keeps
textual Files outside the translation-unit set.

For each logical include string, inspect directory ancestors of only the owner's
explicit srcs/hdrs Files. Match complete trailing directory segments, not arbitrary
substrings. Thus `include` selects `components/plugins/include` from a declared
`components/plugins/include/nested/api.h`. Source contents, dependency inventories,
CMake interpretation and directory discovery do not participate. Independent
matches, including equal directory names in different repositories, fail with
candidate diagnostics; longer relative directory strings distinguish directories.
Identical directory paths in different repositories require separate component
declarations, combined through explicit dependency interfaces.
No implicit longest-common-ancestor component root or first-file heuristic exists.

Repository identity, logical file paths and physical execution paths come from
Bazel File metadata after label/alias resolution. Source and generated Files at
one logical directory project to their real physical directories; no canonical
repository names, external/output prefixes or user-written execpath expressions
are required. Search order follows the attribute list with stable deduplication.
Within one logical directory, source projections precede generated projections;
equal-kind projections use lexical physical-path order, independent of File order.

Unmatched directories remain package-relative. Dot and paths containing parent
segments always remain package-relative, with lexical normalization and rejection
of execution-root escapes. Absolute paths, backslashes, colons, NUL and variable
expansion syntax fail. TreeArtifact contents cannot establish directory matches
at analysis time. Generated regular Files must expose the logical layout they
want projected. Ordinary File metadata suffices; no new repository view, download,
configure action, public root attribute or generation wrapper is introduced.

Keep public header lists distinct from input membership. Public headers retain
provider-owned declared source/textual candidates through public and active group
interfaces so indirect/macro includes remain complete. Local consumers use those
bindings without forwarding them through local edges. This conservative binding
does not publish internal headers or local paths and does not emulate rules_cc
header-access enforcement. Textual C, unusual extensions, forced/macro includes
and assembler incbin remain valid declared compiler inputs.

File membership, classification and path resolution are analysis/planning concerns,
not native Configure metadata. Pure header-content/include edits leave the native
Configure projection equal; the complete SDK inventory can still invalidate it.
Changing rules, compiler paths or request artifact identities can invalidate caches
at upgrade. Subsequent header bytes never identify include directories or outputs.

Alternatives rejected: requiring users to construct execpaths exposes Bazel layout
instead of the component contract; implicit parent exports conflate hdrs and
includes; filesystem searches can acquire undeclared inputs; common-prefix root
inference changes meaning with unrelated source additions; choosing the first
matching directory silently changes header precedence. Explicit ambiguity errors
retain reviewable inputs while the Plugins example needs only `includes = ["include"]`.

## Compilation Configuration

Source-based `cc_library` nodes are bridged as source declarations and compiled
by individual image compiler actions with the resolved SDK machine/ABI and C dialect.
Their host-built archives are not linked into image. Generated source/header
producers remain normal Bazel dependencies of the compile plan and relevant units. Ordinary analysis can
still create host-configured targets/actions; only artifact reachability proves
whether those actions are required.

The source bridge retains declared includes, quote/system includes, public/local
defines, copts, linkopts and alwayslink for its supported library subset. Function/
data sections support image garbage collection. Its optimization follows Bazel
mode: fastbuild -Og, dbg -O0 -g, opt -O2. SDK/native components retain their imported
application and per-component options. Explicit native C++ standard selection
replaces imported -std options; own copts retain their final precedence.

This does not emulate every `cc_binary` feature, native C++ transition, aspect or
link mode. The bridge is not a general conversion of arbitrary third-party rule
implementations into source libraries. A non-source static CcInfo dependency is
already compiled and must match the image ABI. Unsupported requirements must
not be silently treated as target-compatible host artifacts.

Machine flags, dialect, libc and compiler compatibility remain semantic inputs.
Equivalent SDK names/configurations do not imply shared ordinary Bazel object
actions across owners: each image owns its object/archive output trees.
Python/runtime normalization is a separate boundary, described by
[ADR 0011](0011-execution-tool-cache-boundaries.md).

## Native Resources And Assembly

`esp_idf_embed(src, mode, logical_name)` declares one regular source or generated
File. PEM resources use mode = "text". Components consume declarations through `deps` or
`local_deps`; images can add pure declarations through `deps`. They export no
include directories or defines. No SDK or compiler is selected at declaration time.
Per-image worker-bound actions emit canonical assembly, and normal compiler
(action-template) expansion uses the SDK-derived ASM context. A shared declaration
in a diamond creates one producer/archive per image. Resource archives are owned
by their resource targets, rather than folded into the consuming component archive;
archive-specific ldgen mappings must use that resource ownership. Different selected declarations
with overlapping generated symbol aliases fail during planning; exclusive branches
may use the same symbol names. Ordinary linker archive/GC semantics still apply.

Logical relative names preserve the upstream symbol/length contract. TEXT adds one
NUL excluded from the reported length. One declared Jinja template owns assembly
syntax. SDK-owned resources instead follow their native CMake producer chains.
The mbedTLS bundle and its target_add_binary_data assembly are both native outputs,
with SDK Kconfig controlling their inputs/options. They do not use the public
resource emitter. PEM embedding does not implicitly configure the SDK trust bundle.
C/CXX/ASM probes remain present in both CMake lifecycles and imported projects.

Pure resource nodes and edges are omitted from the Configure graph projection.
Separately declared payload bytes remain outside Configure; one payload changes
its own producer without renaming other outputs. SDK-backed files also belong to
the conservative SDK inventory, so modifying a mutable SDK can rerun Configure.
Conservative textual/include candidate sets can retain additional Files; exact
one-object invalidation is not promised. Inactive branches emit no compiler/archive
actions, although their resource producers can execute as planning dependencies.
No new target labels are created after Kconfig execution.

## Static Linking

Collect supported static archives, transitive user flags and additional inputs
from non-source CcInfo link contexts. Prefer non-PIC static archives and fall back
to PIC-static archives. Source bridge nodes contribute their own retained linkopts
and newly compiled archive. Preserve dependency diamonds without duplicate ordinary
archive arguments, merging duplicate alwayslink requests to the strongest value.

Group local application and ordinary archives before SDK archives so reverse
references can be rescanned. Scope whole-archive requests with linker state
push/restore. Preserve SDK archive order/repetitions, scripts, forced symbols and
system libraries. Ordinary archives participate in ldgen as well as final linking.
Native `alwayslink` uses the same scoped retention as ordinary static archives.
Native `linker_fragments` feed the selected SDK ldgen invocation through the
archive index. Their contents are link inputs, not configuration or compiler
inputs. Header-only nodes contribute interfaces without inventing object work.

Dynamic/interface-only non-source dependencies, linkstamps and Bazel LTO inputs are
outside the supported static-input contract; the non-source CcInfo path rejects
them. The source bridge's retained attribute subset is explicit and does not imply
all features accepted by native cc_library are implemented. ABI provenance of
prebuilt inputs remains the caller's responsibility.

## Cache And Analysis Consequences

A source edit reruns planning and its own compiler action when other projected
recipes and inputs are equal. Headers can reach several units through conservative
include scopes; textual sources remain valid header inputs. A local option edit
changes the owning units' recipes. Archives consume their actual member objects.

Different image labels, profiles or SDK bindings retain independent output
ownership. Equal machine contracts alone do not imply shared objects across them.
False Kconfig branches remain available to planning but produce no compiler/archive
actions or public interface. Source-list changes add/remove unit entries without
renaming unrelated objects. Complete compiler/runtime inputs remain conservative;
a private threadpool or persistent object cache is not used.

## Alternatives And Validation

Linking host-produced archives would violate target ABI; changing native cc_library
rules after CMake execution cannot create new analyzed toolchain transitions.
The source bridge supports ordinary/generated declarations within those constraints.

Test binary/text symbol and length semantics, SDK ASM flags, local interface
isolation, native fragments and registration-only plugin retention. Test generated and header-only libraries, empty nodes, quote/system includes,
local/public defines, C++ standards, dependency diamonds, PIC fallback, alwayslink
precedence/scopes, reverse references and additional ldgen inputs. Reject unsupported
static link contracts and foreign SDK selections. Inspect actual machine/dialect/
optimization flags and ABI agreement, separately from analyzed host views.
Only real SDK builds establish resulting image linkage and behavior.
