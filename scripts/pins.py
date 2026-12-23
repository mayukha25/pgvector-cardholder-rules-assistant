#!/usr/bin/env python3
"""Keep every version in the repository pinned (plan task T0.5, register item M-07).

    python3 scripts/pins.py check            # static check, no network; use in CI
    python3 scripts/pins.py check --strict   # also fail while any container image is unpinned
    python3 scripts/pins.py images           # needs Docker with registry access: pin images to digests
    python3 scripts/pins.py images --set ollama/ollama=<version>   # replace a floating tag first
    python3 scripts/pins.py models write nomic-embed-text llama3.2:3b   # record Ollama model digests
    python3 scripts/pins.py models verify    # compare the running Ollama with deploy/models.lock
    python3 scripts/pins.py lock             # regenerate requirements.lock files (needs uv)

What is pinned and where:
  * Python packages: each service has requirements.txt (the direct packages, written by hand) and
    requirements.lock (every package with hashes, generated). Dockerfiles install the lock with --require-hashes.
  * Container images: docker-compose.yml `image:` lines and Dockerfile `FROM` lines must read
    name:tag@sha256:<digest>. A floating tag such as :latest is never accepted.
  * Models: deploy/models.lock lists each Ollama model with its digest.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK_DIRS = [".", "orchestrator", "workers"]  # training/ is Apple-Silicon only (MLX) and is not containerised
IMAGE_FILES = ["docker-compose.yml", "orchestrator/Dockerfile", "workers/Dockerfile"]
MODELS_LOCK = ROOT / "deploy" / "models.lock"
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")


# ---------------------------------------------------------------------------------------------------- images
def image_refs(path: Path) -> list[tuple[int, str]]:
    """(line number, image reference) for each `image:` line in a compose file or `FROM` line in a Dockerfile."""
    out = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        code = line.split("#", 1)[0].strip()
        m = re.match(r"image:\s*(\S+)$", code) if path.suffix in (".yml", ".yaml") else re.match(r"FROM\s+(?:--\S+\s+)?(\S+)", code, re.I)
        if m and m.group(1).lower() != "scratch" and "$" not in m.group(1):
            out.append((n, m.group(1).strip("\"'")))
    return out


def image_problem(ref: str) -> str | None:
    """None if the reference is pinned, else why not."""
    name = ref.split("@", 1)[0]
    last = name.rsplit("/", 1)[-1]
    tag = last.split(":", 1)[1] if ":" in last else ""
    if tag in ("", "latest"):
        return "floating tag (:latest or no tag)"
    if not DIGEST.search(ref):
        return "no @sha256 digest"
    return None


def check_images() -> list[str]:
    problems = []
    for rel in IMAGE_FILES:
        p = ROOT / rel
        if p.exists():
            for n, ref in image_refs(p):
                why = image_problem(ref)
                if why:
                    problems.append(f"{rel}:{n}  {ref}  ->  {why}")
    return problems


def resolve_digest(ref: str) -> str:
    out = subprocess.run(["docker", "buildx", "imagetools", "inspect", ref], capture_output=True, text=True)
    m = re.search(r"^Digest:\s+(sha256:[0-9a-f]{64})", out.stdout, re.M)
    if out.returncode or not m:
        raise SystemExit(f"could not resolve {ref}: {(out.stderr or out.stdout).strip()[:200]}")
    return m.group(1)


def pin_images(overrides: dict[str, str]) -> int:
    changed = 0
    for rel in IMAGE_FILES:
        p = ROOT / rel
        if not p.exists():
            continue
        lines = p.read_text().splitlines(keepends=True)
        for n, ref in image_refs(p):
            repo = ref.split("@", 1)[0].rsplit(":", 1)[0] if ":" in ref.split("/")[-1] else ref.split("@", 1)[0]
            tag = overrides.get(repo) or (ref.split("@", 1)[0].rsplit(":", 1)[1] if ":" in ref.split("@", 1)[0].split("/")[-1] else "")
            if tag in ("", "latest"):
                raise SystemExit(f"{rel}:{n} {ref} has a floating tag; choose a version with --set {repo}=<version>")
            new = f"{repo}:{tag}@{resolve_digest(f'{repo}:{tag}')}"
            if new != ref:
                lines[n - 1] = lines[n - 1].replace(ref, new)
                changed += 1
                print(f"{rel}:{n}  {ref}  ->  {new}")
        p.write_text("".join(lines))
    return changed


# ----------------------------------------------------------------------------------------------- python locks
def parse_lock(text: str) -> dict[str, tuple[str, int]]:
    """{package: (version, number of hashes)} from a pip-compile --generate-hashes file."""
    pkgs, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^([A-Za-z0-9_.\-]+)==(\S+?)(?:\s*\\)?$", line)
        if m:
            cur = m.group(1).lower().replace("_", "-")
            pkgs[cur] = (m.group(2), 0)
        elif cur and "--hash=sha256:" in line:
            v, n = pkgs[cur]
            pkgs[cur] = (v, n + 1)
    return pkgs


def direct_pins(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        m = re.match(r"^([A-Za-z0-9_.\-]+)==(\S+)$", line)
        if m:
            out[m.group(1).lower().replace("_", "-")] = m.group(2)
        elif line:
            out[line] = "UNPINNED"
    return out


def check_locks() -> list[str]:
    problems = []
    for d in LOCK_DIRS:
        req, lock = ROOT / d / "requirements.txt", ROOT / d / "requirements.lock"
        label = f"{d}/requirements"
        if not lock.exists():
            problems.append(f"{label}.lock is missing (run: python3 scripts/pins.py lock)")
            continue
        pkgs = parse_lock(lock.read_text())
        for name, ver in direct_pins(req.read_text()).items():
            if ver == "UNPINNED":
                problems.append(f"{label}.txt: {name!r} is not pinned with ==")
            elif name not in pkgs:
                problems.append(f"{label}.lock does not contain {name}")
            elif pkgs[name][0] != ver:
                problems.append(f"{label}.lock has {name}=={pkgs[name][0]} but requirements.txt says =={ver}")
        for name, (ver, n) in pkgs.items():
            if n == 0:
                problems.append(f"{label}.lock: {name}=={ver} has no hash")
    for rel in ("orchestrator/Dockerfile", "workers/Dockerfile"):
        text = (ROOT / rel).read_text()
        if "--require-hashes" not in text or "requirements.lock" not in text:
            problems.append(f"{rel} does not install requirements.lock with --require-hashes")
    return problems


def lock_all() -> None:
    for d in LOCK_DIRS:
        subprocess.run(["uv", "pip", "compile", "requirements.txt", "--universal", "--python-version", "3.11",
                        "--generate-hashes", "--no-header", "-q", "-o", "requirements.lock"], cwd=ROOT / d, check=True)
        print(f"locked {d}/requirements.lock")


# ------------------------------------------------------------------------------------------------- models
def ollama_digests(host: str) -> dict[str, str]:
    with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=10) as r:
        return {m["name"]: m["digest"] for m in json.load(r)["models"]}


def read_models_lock() -> dict[str, str]:
    if not MODELS_LOCK.exists():
        return {}
    rows = [l.split() for l in MODELS_LOCK.read_text().splitlines() if l.strip() and not l.startswith("#")]
    return {r[0]: r[1] for r in rows}


def models_write(names: list[str], host: str) -> None:
    have = ollama_digests(host)
    lock = read_models_lock()
    for n in names:
        key = n if ":" in n else n + ":latest"
        if key not in have:
            raise SystemExit(f"{n} is not in the Ollama at {host}; pull or create it first")
        lock[key] = "sha256:" + have[key].removeprefix("sha256:")
    MODELS_LOCK.parent.mkdir(exist_ok=True)
    MODELS_LOCK.write_text("# model digest lock (scripts/pins.py models write); the full model files go to the registry (T0.3)\n"
                           + "".join(f"{k} {v}\n" for k, v in sorted(lock.items())))
    print(f"wrote {MODELS_LOCK} with {len(lock)} models")


def models_verify(host: str) -> list[str]:
    lock = read_models_lock()
    if not lock:
        return ["deploy/models.lock is missing or empty (run: scripts/pins.py models write <names>)"]
    have = {k: "sha256:" + v.removeprefix("sha256:") for k, v in ollama_digests(host).items()}
    out = []
    for name, digest in lock.items():
        if name not in have:
            out.append(f"{name}: not present in Ollama")
        elif have[name] != digest:
            out.append(f"{name}: digest {have[name][:19]}... differs from the lock {digest[:19]}...")
    return out


# ------------------------------------------------------------------------------------------------------ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("--strict", action="store_true")
    i = sub.add_parser("images"); i.add_argument("--set", action="append", default=[], metavar="REPO=TAG")
    sub.add_parser("lock")
    m = sub.add_parser("models"); m.add_argument("action", choices=["write", "verify"]); m.add_argument("names", nargs="*")
    m.add_argument("--host", default=os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    a = ap.parse_args(argv)

    if a.cmd == "check":
        problems = check_locks()
        unpinned = check_images()
        for p in problems:
            print("FAIL", p)
        for p in unpinned:
            print("FAIL" if a.strict else "WARN", p)
        print(f"{len(problems)} lock problems, {len(unpinned)} unpinned images" + ("" if a.strict else " (images are only failures with --strict)"))
        return 1 if problems or (a.strict and unpinned) else 0
    if a.cmd == "images":
        over = dict(s.split("=", 1) for s in a.set)
        print(f"{pin_images(over)} image references pinned")
        return 0
    if a.cmd == "lock":
        lock_all()
        return 0
    if a.action == "write":
        models_write(a.names, a.host)
        return 0
    problems = models_verify(a.host)
    for p in problems:
        print("FAIL", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
