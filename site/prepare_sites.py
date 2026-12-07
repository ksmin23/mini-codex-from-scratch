"""Build and stage the guide in a separate, existing ChatGPT Sites checkout."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import RESOURCE_DOCUMENTS, ROOT, SITE, ZIP_NAME, read_toml, stage_resources


def current_sources():
    config = read_toml(SITE / "curriculum.toml")
    paths = [SITE / name for name in (
        "README.md", "build.py", "prepare_sites.py", "curriculum.toml", "guide.css",
        "guide-icon.png", "copy-code.js", "package.json", "package-lock.json", "verify.mjs",
    )]
    paths.extend(path for path in (SITE / "content").rglob("*")
                 if path.is_file() and path.suffix in {".md", ".toml"})
    for chapter in config["chapters"]:
        directory = ROOT / chapter["path"]
        paths.append(directory / "README.md")
        for stage in chapter["stages"]:
            paths.append(directory / stage / "README.md")
            readme, image, _, _ = stage_resources(f"{chapter['path']}/{stage}")
            paths.extend((readme, image))
            paths.extend(readme.with_name(name) for name in RESOURCE_DOCUMENTS)
    paths.append(ROOT / "learning-resources/shared/README.md")
    return sorted(path.relative_to(ROOT) for path in paths)


def copy_sources(source, destination, paths):
    for path in paths:
        src = source / path
        dst = destination / path
        if (not src.is_file() or not src.resolve().is_relative_to(source)
                or dst.resolve() != dst):
            raise ValueError(f"Invalid guide source or destination: {path}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)


def read_sites_checkout(checkout):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=checkout, text=True).strip()

    if checkout.is_relative_to(ROOT) or ROOT.is_relative_to(checkout):
        raise ValueError("Use the separate checkout returned by the Sites source helper.")
    if Path(git("rev-parse", "--show-toplevel")).resolve() != checkout:
        raise ValueError("Use the Sites Git checkout root.")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("The Sites checkout has pending changes. Review them before staging a new version.")
    manifest = checkout / ".openai/hosting.json"
    if manifest.resolve() != manifest:
        raise ValueError("The Sites hosting manifest cannot be a symlink.")
    hosting = json.loads(manifest.read_text(encoding="utf-8"))
    if not hosting.get("project_id") or hosting.get("static", {}).get("directory") != "dist":
        raise ValueError("The existing Sites project must use static.directory = dist.")
    dist = checkout / "dist"
    if dist.is_symlink() or (dist.exists() and not dist.is_dir()):
        raise ValueError("The Sites dist destination must be a regular directory.")
    ignored = subprocess.run(["git", "check-ignore", "--quiet", "dist/index.html"], cwd=checkout)
    if git("ls-files", "--", "dist") or ignored.returncode != 0:
        raise ValueError("The Sites checkout must ignore its generated dist directory.")
    for name in ("SOURCE.md", "UPSTREAM-SNAPSHOT.json"):
        if (checkout / name).is_symlink():
            raise ValueError(f"The Sites provenance file cannot be a symlink: {name}")
    return hosting["project_id"]


def prepare(checkout, demo_zip):
    project_id = read_sites_checkout(checkout)
    if not (SITE / "node_modules/.bin/myst").is_file():
        raise ValueError("Install the locked site dependencies with npm ci --prefix site.")
    paths = current_sources()
    with TemporaryDirectory(prefix="mini-codex-sites-source-") as temporary:
        snapshot = Path(temporary).resolve()
        copy_sources(ROOT, snapshot, paths)
        (snapshot / "site/node_modules").symlink_to(SITE / "node_modules", target_is_directory=True)
        snapshot_zip = snapshot / ZIP_NAME
        shutil.copyfile(demo_zip, snapshot_zip)
        subprocess.run(["python3.12", "site/build.py", "--target", "sites", "--demo-zip", str(snapshot_zip)],
                       cwd=snapshot, check=True)
        built = snapshot / "site/dist/sites/dist"
        with TemporaryDirectory(prefix=".mini-codex-sites-", dir=checkout) as temporary_dist:
            staging = Path(temporary_dist)
            staged_dist = staging / "built"
            shutil.copytree(built, staged_dist)
            copy_sources(snapshot, checkout, paths)
            dist = checkout / "dist"
            backup = staging / "previous"
            if dist.exists():
                dist.rename(backup)
            try:
                staged_dist.rename(dist)
            except OSError:
                if backup.exists():
                    backup.rename(dist)
                raise
        provenance = {"source_head": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                              cwd=ROOT, text=True).strip(),
                      "guide_sources": {str(path): hashlib.sha256((snapshot / path).read_bytes()).hexdigest()
                                        for path in paths},
                      "demo_zip_sha256": hashlib.sha256(
                          (dist / "downloads" / ZIP_NAME).read_bytes()).hexdigest()}
        (checkout / "UPSTREAM-SNAPSHOT.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
        (checkout / "SOURCE.md").write_text(
            "# Mini-Codex guide deployment\n\n"
            "See [UPSTREAM-SNAPSHOT.json](UPSTREAM-SNAPSHOT.json) for the upstream HEAD, exact guide input "
            "digests and demo ZIP checksum. The input digests also cover changes from the working tree.\n",
            encoding="utf-8",
        )
    return {"checkout_path": str(checkout), "project_id": project_id, "published": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--demo-zip", type=Path, default=ROOT / "dist/education" / ZIP_NAME)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.checkout.resolve(), args.demo_zip.resolve())))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
