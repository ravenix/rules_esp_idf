"""Canonical UTF-8 JSON and SHA-256 primitives shared by adapters."""

import hashlib
import json
from pathlib import Path


def esp_idf_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def esp_idf_write_json(path, value):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(esp_idf_json(value) + "\n", encoding="utf-8")


def esp_idf_digest(value):
    return hashlib.sha256(esp_idf_json(value).encode()).hexdigest()


def esp_idf_file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
