"""Tests for scripts/pins.py (plan task T0.5). No network and no Docker needed."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pins", ROOT / "scripts" / "pins.py")
pins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pins)

D = "@sha256:" + "a" * 64


def test_image_problem_rules():
    assert pins.image_problem("ollama/ollama:latest") is not None
    assert pins.image_problem("ollama/ollama") is not None
    assert pins.image_problem("pgvector/pgvector:pg18") == "no @sha256 digest"
    assert pins.image_problem("python:3.11-slim" + D) is None
    assert pins.image_problem("ollama/ollama:latest" + D) is not None, "a digest does not excuse a floating tag"
    assert pins.image_problem("host:5000/team/img:1.2" + D) is None, "a registry port is not a tag"


def test_image_refs_in_compose_and_dockerfile(tmp_path):
    c = tmp_path / "c.yml"
    c.write_text("services:\n  a:\n    image: pgvector/pgvector:pg18  # comment\n  b:\n    build:\n      context: .\n")
    assert pins.image_refs(c) == [(3, "pgvector/pgvector:pg18")]
    d = tmp_path / "Dockerfile"
    d.write_text("FROM python:3.11-slim AS base\nFROM scratch\nFROM ${BASE}\nRUN echo FROM x\n")
    assert pins.image_refs(d) == [(1, "python:3.11-slim")]


def test_parse_lock_counts_hashes():
    text = "foo==1.0 \\\n    --hash=sha256:aa \\\n    --hash=sha256:bb\n    # via bar\nbar-baz==2 \\\n    --hash=sha256:cc\nnohash==3\n"
    got = pins.parse_lock(text)
    assert got == {"foo": ("1.0", 2), "bar-baz": ("2", 1), "nohash": ("3", 0)}


def test_direct_pins():
    got = pins.direct_pins("fastapi==0.110.0\nPyYAML>=6  # loose\n# comment\nuvicorn==0.28.0\n")
    assert got == {"fastapi": "0.110.0", "uvicorn": "0.28.0", "PyYAML>=6": "UNPINNED"}


def test_repo_lock_files_are_consistent():
    """The committed lock files match their requirements.txt, have hashes everywhere, and the Dockerfiles use them."""
    assert pins.check_locks() == []


def test_models_lock_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(pins, "MODELS_LOCK", tmp_path / "deploy" / "models.lock")
    monkeypatch.setattr(pins, "ollama_digests", lambda host: {"nomic-embed-text:latest": "0a" * 32, "llama3.2:3b": "bb" * 32})
    pins.models_write(["nomic-embed-text", "llama3.2:3b"], "x")
    assert pins.read_models_lock() == {"llama3.2:3b": "sha256:" + "bb" * 32, "nomic-embed-text:latest": "sha256:" + "0a" * 32}
    assert pins.models_verify("x") == []
    monkeypatch.setattr(pins, "ollama_digests", lambda host: {"nomic-embed-text:latest": "cc" * 32, "llama3.2:3b": "bb" * 32})
    bad = pins.models_verify("x")
    assert len(bad) == 1 and bad[0].startswith("nomic-embed-text:latest")


def test_pin_images_rewrites_and_refuses_floating_tags(tmp_path, monkeypatch):
    (tmp_path / "orchestrator").mkdir(); (tmp_path / "workers").mkdir()
    (tmp_path / "docker-compose.yml").write_text("services:\n  o:\n    image: ollama/ollama:latest\n  p:\n    image: pgvector/pgvector:pg18\n")
    monkeypatch.setattr(pins, "ROOT", tmp_path)
    monkeypatch.setattr(pins, "resolve_digest", lambda ref: "sha256:" + "d" * 64)
    try:
        pins.pin_images({})
        raise AssertionError("expected a refusal for :latest")
    except SystemExit as e:
        assert "--set ollama/ollama" in str(e)
    assert pins.pin_images({"ollama/ollama": "0.9.0"}) == 2
    text = (tmp_path / "docker-compose.yml").read_text()
    assert "ollama/ollama:0.9.0@sha256:" + "d" * 64 in text and "pgvector/pgvector:pg18@sha256:" + "d" * 64 in text
    assert pins.check_images() == []
