#!/usr/bin/env python3
"""Build Koma sources and produce release assets.

For every source in sources.json this script:
  1. compiles the source crate to wasm32-unknown-unknown (release, size optimised),
  2. reads the source identity from the compiled WASM through koma-source-dev,
  3. writes manifest.json and packs manifest.json + source.wasm + icon into a .koma,
  4. emits a flat GitHub Release layout in dist/release/ (index.json, repo.json,
     packages and icons) that Koma can subscribe to via
     https://github.com/<owner>/<repo>/releases/latest/download/index.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DIST = ROOT / "dist"
RELEASE_DIR = DIST / "release"
ICON_VALIDATOR = SCRIPTS / "validate-source-icon.py"
METADATA_READER = SCRIPTS / "read-source-localized-metadata.py"
ARCHIVE_WRITER = SCRIPTS / "create-koma-archive.py"
WASM_TARGET = "wasm32-unknown-unknown"
WASM_RUSTFLAGS = "-C target-feature=-reference-types -C link-arg=--strip-all"
EXE = ".exe" if os.name == "nt" else ""


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def run(cmd: list[str], env: dict[str, str] | None = None, capture: bool = False) -> str:
    result = subprocess.run(cmd, cwd=ROOT, env=env, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout if capture else ""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def crate_name(source_dir: Path) -> str:
    for line in (source_dir / "Cargo.toml").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("name") and "=" in stripped and stripped.startswith("name"):
            value = stripped.split("=", 1)[1].strip()
            if value.startswith('"') and value.endswith('"'):
                return value[1:-1]
    raise SystemExit(f"cannot read crate name from {source_dir / 'Cargo.toml'}")


def build_runner() -> Path:
    runner = ROOT / "target" / "release" / f"koma-source-dev{EXE}"
    if not runner.exists():
        log("▸ Building dev runner (koma-source-dev)...")
        run(["cargo", "build", "--locked", "--release", "-p", "koma-source-dev"])
    if not runner.exists():
        raise SystemExit("koma-source-dev binary not found after build")
    return runner


def build_wasm(crate: str) -> Path:
    env = os.environ.copy()
    env["CARGO_TARGET_WASM32_UNKNOWN_UNKNOWN_RUSTFLAGS"] = WASM_RUSTFLAGS
    env["CARGO_PROFILE_RELEASE_PANIC"] = "abort"
    env["CARGO_PROFILE_RELEASE_LTO"] = "true"
    env["CARGO_PROFILE_RELEASE_OPT_LEVEL"] = "z"
    log(f"▸ Building {crate} ({WASM_TARGET}, release)...")
    run(["cargo", "build", "--locked", "--release", "--target", WASM_TARGET, "-p", crate], env=env)
    wasm = ROOT / "target" / WASM_TARGET / "release" / f"{crate}.wasm"
    if not wasm.exists():
        raise SystemExit(f"missing wasm output: {wasm}")
    return wasm


def source_info(runner: Path, wasm: Path) -> dict:
    output = run([str(runner), "info", str(wasm)], capture=True)
    payload = json.loads(output)
    info = payload.get("data", {}).get("sourceInfo")
    if not isinstance(info, dict):
        raise SystemExit(f"unexpected info output: {output[:400]}")
    return info


def read_metadata(source_dir: Path) -> dict:
    output = run([sys.executable, str(METADATA_READER), str(source_dir / "metadata.json"),
                  "--require-homepage"], capture=True)
    return json.loads(output)


def source_icon(source_dir: Path) -> str:
    return run([sys.executable, str(ICON_VALIDATOR), "--source-dir", str(source_dir),
                "--print-name"], capture=True).strip()


def build_one(entry: dict, runner: Path, build: bool) -> dict:
    name = entry["name"]
    source_dir = ROOT / "sources" / entry.get("dir", name)
    if not source_dir.is_dir():
        raise SystemExit(f"source directory missing: {source_dir}")
    metadata = json.loads((source_dir / "metadata.json").read_text(encoding="utf-8"))
    crate = crate_name(source_dir)

    if build:
        wasm = build_wasm(crate)
    else:
        wasm = ROOT / "target" / WASM_TARGET / "release" / f"{crate}.wasm"
        if not wasm.exists():
            raise SystemExit(f"--no-build requested but {wasm} does not exist")

    max_bytes = int(metadata.get("wasmBuild", {}).get("maxBytes") or 0)
    if max_bytes and wasm.stat().st_size > max_bytes:
        raise SystemExit(f"{name}: WASM exceeds wasmBuild.maxBytes ({wasm.stat().st_size} > {max_bytes})")

    info = source_info(runner, wasm)
    src_id, version = info["id"], info["version"]
    min_app = entry.get("minAppVersion") or "0.1.0"
    nsfw = bool(entry.get("nsfw", False))

    projected = read_metadata(source_dir)
    if projected.get("requiredHostFeatures"):
        # Feature-aware clients are required; keep the shared compatibility guard.
        min_app = "1.8.3"

    icon_name = source_icon(source_dir)
    web_origins = []
    origins_file = source_dir / "web-session-origins.json"
    if origins_file.exists():
        web_origins = json.loads(origins_file.read_text(encoding="utf-8"))

    manifest = {
        "id": src_id,
        "name": info["name"],
        "version": version,
        "lang": info["language"],
        "nsfw": nsfw,
        "author": info["author"],
        "description": info.get("description") or "",
        "contentRating": info.get("contentRating") or "unknown",
        "minAppVersion": min_app,
        "icon": icon_name,
    }
    manifest.update(projected)
    if web_origins:
        manifest["webSessionOrigins"] = web_origins

    pkg_dir = DIST / "pkg" / name
    if pkg_dir.exists():
        shutil.rmtree(pkg_dir)
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
    shutil.copyfile(wasm, pkg_dir / "source.wasm")
    shutil.copyfile(source_dir / icon_name, pkg_dir / icon_name)
    run([sys.executable, str(ICON_VALIDATOR), "--package-dir", str(pkg_dir)])

    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    pkg_name = f"{name}-{version}.koma"
    pkg_path = RELEASE_DIR / pkg_name
    if pkg_path.exists():
        pkg_path.unlink()
    subprocess.run([sys.executable, str(ARCHIVE_WRITER), str(pkg_path),
                    "manifest.json", "source.wasm", icon_name], cwd=pkg_dir, check=True)

    icon_hash = hashlib.sha256((pkg_dir / icon_name).read_bytes()).hexdigest()[:24]
    release_icon = f"{name}-icon-{icon_hash}{Path(icon_name).suffix}"
    shutil.copyfile(pkg_dir / icon_name, RELEASE_DIR / release_icon)
    run([sys.executable, str(ICON_VALIDATOR), "--icon", str(RELEASE_DIR / release_icon)])

    # Keep attribution files next to the package inside dist for archival use.
    for extra in ("LICENSE", "NOTICE"):
        candidate = source_dir / extra
        if candidate.exists():
            shutil.copyfile(candidate, RELEASE_DIR / f"{name}-{extra}")

    log(f"  ✓ {pkg_name} ({pkg_path.stat().st_size} bytes), icon {release_icon}")

    index_entry = {
        "id": src_id,
        "name": info["name"],
        "version": version,
        "lang": info["language"],
        "nsfw": nsfw,
        "author": info["author"],
        "description": info.get("description") or "",
        "contentRating": info.get("contentRating") or "unknown",
        "pkg": pkg_name,
        "sha256": sha256_file(pkg_path),
        "icon": release_icon,
        "minAppVersion": min_app,
    }
    projected_for_index = dict(projected)
    mihon = projected_for_index.pop("mihonImport", None)
    projected_for_index.pop("comments", None)
    index_entry.update(projected_for_index)
    if mihon:
        index_entry["mihonSourceIds"] = mihon.get("sourceIds", [])
    distribution = metadata.get("distribution") or {"available": True}
    index_entry.update(distribution)
    return index_entry


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", default=[], help="only build the named source(s)")
    parser.add_argument("--no-build", action="store_true", help="reuse existing WASM output without compiling")
    parser.add_argument("--no-runner", action="store_true", help="do not build koma-source-dev")
    args = parser.parse_args()

    registry = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    entries = registry["sources"]
    if args.source:
        wanted = set(args.source)
        unknown = wanted - {e["name"] for e in entries}
        if unknown:
            raise SystemExit(f"unknown source(s): {', '.join(sorted(unknown))}")
        entries = [e for e in entries if e["name"] in wanted]

    runner = build_runner() if not args.no_runner else ROOT / "target" / "release" / f"koma-source-dev{EXE}"
    if not runner.exists():
        raise SystemExit(f"dev runner not found: {runner}")

    if RELEASE_DIR.exists():
        shutil.rmtree(RELEASE_DIR)
    RELEASE_DIR.mkdir(parents=True)

    index = []
    for entry in entries:
        index.append(build_one(entry, runner, build=not args.no_build))

    index.sort(key=lambda item: (item["name"], item["id"]))
    published = [{k: v for k, v in item.items() if k not in ("available", "reason")} for item in index]
    (RELEASE_DIR / "index.json").write_text(json.dumps(published, ensure_ascii=False, separators=(",", ":")) + "\n",
                                            encoding="utf-8", newline="\n")

    repo_file = ROOT / "repo.json"
    if repo_file.exists():
        shutil.copyfile(repo_file, RELEASE_DIR / "repo.json")

    versions = sorted({item["version"] for item in index})
    (RELEASE_DIR / "version.txt").write_text(versions[-1] + "\n", encoding="utf-8", newline="\n")

    log(f"  ✓ index.json ({len(index)} source(s)), version {', '.join(versions)}")
    log(f"Done. Release assets in {RELEASE_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
