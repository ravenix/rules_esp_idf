"""Execution policy for every productive image subprocess, including templates."""

# Origin: Bazel execution-requirements block-network policy; ADR 0015.
# Rationale: All productive BUILD spawns deny network; repository resolution/transport remain separate.
ESP_IDF_IMAGE_EXECUTION_REQUIREMENTS = {"block-network": "1"}
