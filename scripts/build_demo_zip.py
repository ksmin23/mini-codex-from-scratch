"""Build the offline browser demo of the committed Chapter 4 app."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import NamedTemporaryFile, TemporaryDirectory
import urllib.error
import urllib.request
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
APP = "ch04-agent-capstone/03-inline-change-feedback"
TEMPLATES = ROOT / "scripts/demo"
ZIP_NAME = "mini-codex-complete-macos-arm64.zip"
SOURCE_FILES = (
    ".npmrc", "package.json", "package-lock.json", "index.html", "tsconfig.json",
    "src", "backend/src", "examples", "requirements-fixture.txt",
    "tests/e2e/fixtures/mcp.toml",
)
WHEELS = (
    (
        "pathspec==0.12.1",
        "pathspec-0.12.1-py3-none-any.whl",
        "cc/20/ff623b09d963f88bfde16306a54e12ee5ea43e9b597108672ff3a408aad6",
        "a0d503e138a4c123b27490a4f7beda6a01c6f288df0e4a8b79c7eb0dc7b4cc08",
    ),
    (
        "pyyaml==6.0.3",
        "pyyaml-6.0.3-cp312-cp312-macosx_11_0_arm64.whl",
        "89/a0/6cf41a19a1f2f3feab0e9c0b74134aa2ce6849093d5517a0c550fe37a648",
        "fc09d0aa354569bc501d4e787133afc08552722d3ab34836a80547331bb5d4a0",
    ),
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def extract_source(ref, into):
    archive = git("archive", ref, "--", *(f"{APP}/{name}" for name in SOURCE_FILES))
    with tarfile.open(fileobj=BytesIO(archive)) as source:
        source.extractall(into, filter="data")
    return into / APP


def download_wheels(destination, wheel_dir):
    destination.mkdir()
    hashes = {}
    for _, name, location, expected in WHEELS:
        if wheel_dir is not None:
            payload = (wheel_dir / name).read_bytes()
        else:
            url = f"https://files.pythonhosted.org/packages/{location}/{name}"
            try:
                with urllib.request.urlopen(url, timeout=30) as response:
                    payload = response.read()
            except urllib.error.URLError as exc:
                raise RuntimeError(
                    f"Cannot fetch {name} from PyPI. Use --wheel-dir with the original wheel files."
                ) from exc
        actual = hashlib.sha256(payload).hexdigest()
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {name}")
        (destination / name).write_bytes(payload)
        hashes[name] = actual
    return hashes


def collect_notices(source):
    lock = json.loads((source / "package-lock.json").read_text(encoding="utf-8"))
    notices = []
    for name, entry in sorted(lock["packages"].items()):
        if not name or entry.get("dev"):
            continue
        folder = source / name
        manifest = folder / "package.json"
        if not manifest.is_file():
            continue
        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        section = [f"{metadata['name']} {metadata['version']} · {metadata.get('license', 'see upstream')}"]
        for file in sorted(folder.iterdir()):
            if file.is_file() and file.name.lower().startswith(("licen", "copying", "notice")):
                section.append(file.read_text(encoding="utf-8", errors="replace").strip())
        notices.append("\n\n".join(section))
    return "\n\n------------------------------------------------------------\n\n".join(notices) + "\n"


def write_zip(package, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, prefix=".demo-", suffix=".tmp", delete=False) as file:
        temporary = Path(file.name)
    try:
        with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
            for file in sorted(package.rglob("*")):
                if file.is_file():
                    info = ZipInfo(file.relative_to(package.parent).as_posix(), (1980, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, file.read_bytes(), compress_type=ZIP_DEFLATED)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD", help="Git commit containing the final app; defaults to HEAD")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist/education")
    parser.add_argument("--wheel-dir", type=Path, help="Use these original wheel files instead of downloading them")
    args = parser.parse_args()
    commit = git("rev-parse", "--verify", "--end-of-options", f"{args.ref}^{{commit}}").decode().strip()
    tree = git("rev-parse", f"{commit}:{APP}").decode().strip()
    output = (args.output_dir / ZIP_NAME).resolve()
    env = {key: value for key, value in os.environ.items()
           if key != "OPENAI_API_KEY" and not key.startswith("VITE_")}

    with TemporaryDirectory(prefix="mini-codex-demo-build-") as temporary:
        work = Path(temporary)
        package = work / "mini-codex-complete"
        package.mkdir()
        source = extract_source(commit, work / "source")
        requirements = (source / "requirements-fixture.txt").read_text(encoding="utf-8")
        pins = {line.partition("#")[0].strip().lower() for line in requirements.splitlines()}
        pins.discard("")
        if pins != {wheel[0] for wheel in WHEELS}:
            raise ValueError("Fixture dependencies changed. Update the bundled wheel pins before building.")
        wheel_hashes = download_wheels(package / "wheelhouse", args.wheel_dir)
        subprocess.run(["npm", "ci"], cwd=source, env=env, check=True)
        subprocess.run(["npm", "run", "build"], cwd=source, env=env, check=True)

        shutil.copytree(source / "backend/src", package / "backend/src")
        shutil.copytree(source / "examples", package / "examples")
        shutil.copytree(source / "dist", package / "web")
        shutil.copy2(source / "requirements-fixture.txt", package)
        (package / "fixtures").mkdir()
        shutil.copy2(source / "tests/e2e/fixtures/mcp.toml", package / "fixtures")
        for name in ("README.md", "run_demo.py"):
            shutil.copy2(TEMPLATES / name, package)
        (package / "THIRD-PARTY-NOTICES.txt").write_text(collect_notices(source), encoding="utf-8")
        manifest = {"source_tree": tree, "platform": "macOS arm64", "python": "3.12",
                    "mode": "fixture", "wheel_sha256": wheel_hashes}
        (package / "build-info.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        write_zip(package, output)
    print(output)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
