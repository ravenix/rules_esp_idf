# Architecture Decisions

These decisions describe the implemented architecture of the independent
`rules_esp_idf` module. Read ownership and phase boundaries in ADR 0001, artifact
execution in ADRs 0002–0004, and Python/tool provisioning in ADRs 0005 and 0007.
ADRs 0008, 0011 and 0016 define the cache identities and build projections those mechanisms must preserve.
The remaining decisions specify configuration, platforms, publication, operator
isolation and validation. Development history belongs to Git; these documents
form one current contract, with its rationale, failures and measured limits.

- [ADR 0001: Independent Rules Module](0001-independent-rules-module.md)
- [ADR 0002: Image Artifact Actions](0002-native-artifact-stages.md)
- [ADR 0003: CMake Metadata As Build Artifacts](0003-sdk-metadata-import.md)
- [ADR 0004: Native Components And Ordinary C/C++ Dependencies](0004-ordinary-cc-dependencies.md)
- [ADR 0005: Live Python Resolution And Stable Snapshots](0005-live-python-resolution.md)
- [ADR 0006: Projects, Independent Configuration And Native Metadata](0006-configuration-and-metadata.md)
- [ADR 0007: SDK Selection And Owned Tool Inventories](0007-release-and-tool-selection.md)
- [ADR 0008: Repository And Action Cache Boundaries](0008-repository-cache-boundaries.md)
- [ADR 0009: SDK-Derived Machine Semantics](0009-sdk-derived-machine-toolchains.md)
- [ADR 0010: Bazel Platforms And SDK Host Adapters](0010-host-and-execution-platforms.md)
- [ADR 0011: Execution Tool Cache Boundaries](0011-execution-tool-cache-boundaries.md)
- [ADR 0012: SDK-Owned Local Commands](0012-operator-local-flashing.md)
- [ADR 0013: Images, Native Layouts And Checked Publication](0013-label-based-image-entry.md)
- [ADR 0014: Standalone Maintenance And Validation](0014-standalone-maintenance-and-validation.md)
- [ADR 0015: CMake v1/v2 Projects And Offline Manifest Resolution](0015-cmake-build-system-adapters.md)
- [ADR 0016: Canonical Build Projections](0016-canonical-build-projections.md)
- [ADR 0017: Traceable Constants And Deterministic Derivation](0017-traceable-constants.md)

- [Signed artifact boundaries](0018-signed-artifact-boundaries.md) define integrated local-key signing and checked trust.
- [Plaintext packages and operator flash encryption](0019-flash-encryption-operator-boundary.md) separate device inputs from build artifacts.

- [Independent TEE images](0020-independent-tee-images.md) bind forward table/interface Files and independent compile owners.
