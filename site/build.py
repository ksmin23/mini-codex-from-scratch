"""Build both static editions of the Mini-Codex guide without publishing."""

import argparse
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib
from zipfile import ZipFile

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
ZIP_NAME = "mini-codex-complete-macos-arm64.zip"
LOOPBACK = "http://127.0.0.1:1420/"
RESOURCE_DOCUMENTS = ("requirements.md", "implementation.md")


def read_toml(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))


def write_text(path, content):
    path.write_text(content, encoding="utf-8")


def render_stage(relative, previous, content, locale, config):
    readme = ROOT / relative / "README.md" if locale.get("stages_from_repo") else content / relative / "README.md"
    source = readme.read_text(encoding="utf-8")
    title = source.splitlines()[0].removeprefix("# ")
    prompt_match = re.search(r"^```text\n(.+?)\n```$", source, flags=re.MULTILINE | re.DOTALL)
    if not prompt_match:
        raise ValueError(f"Stage prompt missing in {readme}")
    prompt = prompt_match[1]
    _, separator, run = source.partition(f"\n## {locale['readme_run']}\n")
    observation = re.search(rf"^\[[^\n]+\]\({re.escape(LOOPBACK)}\)[^\n]*", run, flags=re.MULTILINE)
    test_heading = f"\n## {locale['readme_test']}\n"
    if not separator or not observation or test_heading not in run[observation.end():]:
        raise ValueError(f"Execution instructions, browser link, or automated checks missing in {readme}")
    before = run[:observation.start()].strip()
    manual_checks, _, automatic_checks = run[observation.start():].partition(test_heading)
    criteria = next((line for line in source.splitlines() if line.startswith(locale["readme_criteria"])), "")
    if previous and not criteria:
        raise ValueError(f"Completion criteria missing in {readme}")
    origin = f"{config['repository']}/tree/{config['source_branch']}"
    start_folder = previous or relative
    start_guide = (f"[{locale['previous_guide']}]({stage_file(previous)})" if previous
                   else f"[{locale['setup_guide']}](setup.md)")
    page = [f"# {title}", start_guide,
            locale.get("continue_hint" if previous else "first_start_hint", ""),
            f"[{locale['start_app']}]({origin}/{start_folder}) · `{start_folder}`"]
    if preparation_heading := locale.get("readme_start"):
        marker = f"\n## {preparation_heading}\n"
        _, found, preparation = source.partition(marker)
        if not found:
            raise ValueError(f"Missing lesson preparation in {readme}")
        preparation = re.split(r"\n## |\n```text\n", preparation, maxsplit=1)[0].strip()
        page.extend((f"## {preparation_heading}", preparation))
    page.extend([
            f"## {locale['prompt']}", locale["copy_hint"],
            f"````{{div}}\n:class: guide-prompt\n\n```text\n{prompt}\n```\n````",
            f"({stage_run_id(relative)})=\n## {locale['readme_run']}", locale["run_hint"],
            before,
            f"## {locale['checks']}", manual_checks.strip(), criteria,
            f"## {locale['readme_test']}", automatic_checks.strip(),
            f"{locale['reference']} [{locale['reference_app']}]({origin}/{relative})"])
    return title, "\n\n".join(part for part in page if part) + "\n"


def stage_file(relative):
    chapter, stage = relative.split("/")
    return f"{chapter.split('-')[0]}-{stage}.md"


def stage_run_id(relative):
    return f"{stage_file(relative).removesuffix('.md')}-app-run"


def stage_resources(relative):
    folder = ROOT / "learning-resources" / relative
    readme = folder / "README.md"
    source = readme.read_text(encoding="utf-8")
    matches = list(re.finditer(r"^!\[[^\n]+?\]\((screenshots/screen\.(?:png|jpg))\)$", source, re.MULTILINE))
    if len(matches) != 1:
        raise ValueError(f"Expected one stage screenshot in {readme}")
    match = matches[0]
    image = folder / match[1]
    if not image.is_file() or image.resolve() != image:
        raise ValueError(f"Invalid stage screenshot: {image}")
    return readme, image, source, match


def render_resources(work, relative):
    readme, image, source, match = stage_resources(relative)
    asset = f"learning-resources/{relative}/{match[1]}"
    destination = work / asset
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(image, destination)
    source = source[:match.start(1)] + asset + source[match.end(1):]
    lesson_link = f"../../../{relative}/README.md"
    if source.count(f"]({lesson_link})") != 1:
        raise ValueError(f"Expected one return link to the lesson in {relative}")
    source = source.replace(f"]({lesson_link})", f"]({stage_file(relative)})", 1)
    filename = f"resources-{stage_file(relative)}"
    lesson_number = "-".join(stage_file(relative).split("-")[:2])
    children = []
    for name in RESOURCE_DOCUMENTS:
        document = readme.with_name(name).read_text(encoding="utf-8")
        detail_file = f"resources-{lesson_number}-{name}"
        write_text(work / detail_file, document.replace("](README.md)", f"]({filename})"))
        source = source.replace(f"]({name})", f"]({detail_file})")
        children.append({"file": detail_file})
    write_text(work / filename, source)
    return {"file": filename, "children": children}, match[0].replace(match[1], asset, 1)


def prepare_book(work, content, locale, config, other_languages):
    toc = [{"file": "index.md"}, {"file": "setup.md"}]
    intro = (content / "index.md").read_text(encoding="utf-8").rstrip()
    setup = (content / "setup.md").read_text(encoding="utf-8").rstrip()
    if not other_languages and locale.get("additional_languages_note"):
        setup += "\n\n" + locale["additional_languages_note"]
    write_text(work / "setup.md", setup + "\n")
    chapter_links = []
    previous = None
    resources = []
    chapters = config["chapters"]
    remaining = locale.get("preview_stage_count", sum(len(chapter["stages"]) for chapter in chapters))
    for index, chapter in enumerate(chapters):
        if not remaining:
            break
        stages = chapter["stages"][:remaining]
        remaining -= len(stages)
        path = chapter["path"]
        chapter_file = f"{path}.md"
        labels = locale["chapters"][path]
        chapter_links.append(f"- [{labels['title']}]({chapter_file}) · {labels['description']}")
        overview = [f"# {labels['title']}", labels["description"], "[← " + locale["title"] + "](index.md)"]
        stage_entries = []
        for name in stages:
            relative = f"{path}/{name}"
            file = stage_file(relative)
            title, page = render_stage(relative, previous, content, locale, config)
            if label := locale.get("resources_label"):
                resource, screenshot = render_resources(work, relative)
                resources.append(resource)
                link = f"[{label}]({resource['file']})"
                if heading := locale.get("design_reference"):
                    marker = f"\n## {locale['prompt']}\n"
                    reference = "\n\n".join((f"## {heading}", locale["design_hint"], screenshot))
                    page = page.replace(marker, f"\n{reference}\n{marker}", 1)
                marker = f"\n## {locale['readme_test']}\n"
                page = page.replace(marker, f"\n{link}\n{marker}", 1)
            write_text(work / file, page)
            overview.append(f"- [{title}]({file})")
            stage_entries.append({"file": file})
            previous = relative
        if remaining and index + 1 < len(chapters):
            following = chapters[index + 1]["path"]
            overview += ["", f"[{locale['next_chapter']} → {locale['chapters'][following]['title']}]({following}.md)"]
        last_stage = f"{path}/{stages[-1]}"
        target = f"{stage_file(last_stage)}#{stage_run_id(last_stage)}"
        overview.extend(["", f"({path}-desktop)=", f"[{locale['chapter_desktop_link']}]({target})"])
        write_text(work / chapter_file, "\n\n".join(overview[:3]) + "\n\n" + "\n".join(overview[3:]) + "\n")
        toc.append({"file": chapter_file, "children": stage_entries})
    appendix_entries = [{"file": "desktop.md"}]
    if resources:
        shared = ROOT / "learning-resources/shared"
        overview = (shared / "README.md").read_text(encoding="utf-8")
        shared_entry = {"file": "resources-shared.md"}
        write_text(work / shared_entry["file"], overview)
        appendix_entries.append({"title": locale["resources_title"], "children": [shared_entry, *resources]})
    toc.append({"title": locale["appendix"], "children": appendix_entries})
    desktop = (content / "desktop.md").read_text(encoding="utf-8").rstrip()
    write_text(work / "desktop.md", desktop + f"\n\n[{locale['final_desktop_link']}]({target})\n")
    home = intro + "\n\n" + "\n".join(chapter_links)
    home += f"\n\n## {locale['appendix']}\n\n- [{locale['desktop_guide']}](desktop.md)"
    if other_languages:
        links = " · ".join(f"[{name}](/languages/{code}.html)" for code, name in other_languages.items())
        home += f"\n\n**{locale['languages']}** · {links}"
    write_text(work / "index.md", home + "\n")
    write_text(work / "myst.yml", json.dumps({
        "version": 1,
        "project": {"title": locale["title"], "description": locale["description"], "toc": toc},
        "site": {"title": locale["title"], "template": "book-theme",
                 "options": {"logo_text": locale["title"], "style": "guide.css",
                             "favicon": "guide-icon.png", "outline_maxdepth": 2}},
    }, ensure_ascii=False, indent=2))
    shutil.copyfile(SITE / "guide.css", work / "guide.css")
    shutil.copyfile(SITE / "guide-icon.png", work / "guide-icon.png")
    return list(page_routes(toc))


def page_routes(entries):
    for entry in entries:
        if "file" in entry:
            yield Path(entry["file"]).stem
        yield from page_routes(entry.get("children", []))


def validate_zip(path):
    with ZipFile(path) as archive:
        required = {f"mini-codex-complete/{name}" for name in
                    ("README.md", "run_demo.py", "web/index.html", "build-info.json")}
        if not required.issubset(archive.namelist()) or archive.testzip():
            raise ValueError(f"Expected the complete Mini-Codex demo ZIP: {path}")
        info = json.loads(archive.read("mini-codex-complete/build-info.json"))
        if (info.get("platform"), info.get("python"), info.get("mode")) != ("macOS arm64", "3.12", "fixture"):
            raise ValueError(f"Expected the Apple Silicon Python 3.12 fixture ZIP: {path}")


def finalize_html(output, pages, language):
    # Install the click listener before the server-rendered controls are visible.
    copy_script = (SITE / "copy-code.js").read_text(encoding="utf-8")
    for page in pages:
        html = output / "index.html" if page == "index" else output / page / "index.html"
        original = html.read_text(encoding="utf-8")
        # The stock book template emits lang="en" regardless of the document language.
        localized = re.sub(r'(<html\b[^>]*\blang=")[^"]+("[^>]*>)', rf'\g<1>{language}\2', original, count=1)
        if "</head>" not in localized:
            raise ValueError(f"Cannot install the guide copy handler in {html}")
        write_text(html, localized.replace("</head>", f"<script>{copy_script}</script></head>", 1))


def build(args):
    config = read_toml(SITE / "curriculum.toml")
    default = config["default_locale"]
    contents = {path.parent.name: path.parent for path in sorted((SITE / "content").glob("*/guide.toml"))}
    locales = {language: read_toml(content / "guide.toml") for language, content in contents.items()}
    if default not in locales or any(not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", key) for key in locales):
        raise ValueError("Use valid locale directory names and include the default locale.")
    stage_count = sum(len(chapter["stages"]) for chapter in config["chapters"])
    for language, locale in locales.items():
        if "preview_stage_count" in locale:
            count = locale["preview_stage_count"]
            if language == default or type(count) is not int or not 1 <= count <= stage_count:
                raise ValueError(f"Invalid preview_stage_count for {language}")
    if not args.include_preview_locales:
        locales = {language: locale for language, locale in locales.items() if "preview_stage_count" not in locale}
    pages_base = args.pages_base if args.pages_base is not None else config["pages_base"]
    if not re.fullmatch(r"(?:/[A-Za-z0-9_-]+)*", pages_base):
        raise ValueError("Pages base must be empty or a path like /mini-codex-app without a trailing slash.")
    validate_zip(args.demo_zip)
    command = SITE / "node_modules/.bin/myst"
    if not command.is_file():
        raise ValueError("Install the locked site dependencies with npm ci --prefix site.")
    targets = {"pages": ("pages", pages_base), "sites": ("sites/dist", "")}
    selected = targets if args.target == "all" else [args.target]
    output = SITE / "dist"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output, prefix=".build-") as temp:
        temp = Path(temp)
        work = temp / "source"
        for language, locale in locales.items():
            other_languages = {code: labels["name"] for code, labels in locales.items() if code != language}
            for target in selected:
                folder = work / target / language
                folder.mkdir(parents=True)
                routes = prepare_book(folder, contents[language], locale, config, other_languages)
                _, base = targets[target]
                suffix = "" if language == default else f"/{language}"
                prefix = base + suffix
                # A relative build base is unsuitable for nested book pages.
                subprocess.run([str(command), "build", "--html", "--strict"], cwd=folder,
                               env={**os.environ, "BASE_URL": prefix}, check=True)
                rendered = folder / "_build/html"
                finalize_html(rendered, routes, language)
                (rendered / "downloads").mkdir()
                shutil.copyfile(args.demo_zip, rendered / "downloads" / ZIP_NAME)
                if other_languages:
                    # MyST prefixes internal links with the current locale's base.
                    # These native browser redirects cross that base without a chooser.
                    homes = {code: f'{base}{"" if code == default else f"/{code}"}/' for code in locales}
                    switch_dir = rendered / "languages"
                    switch_dir.mkdir()
                    for code, name in other_languages.items():
                        destination_url = escape(homes[code], quote=True)
                        label = escape(name)
                        write_text(switch_dir / f"{code}.html",
                                   f'<!doctype html><html lang="{code}"><meta charset="utf-8">'
                                   f'<meta http-equiv="refresh" content="0; url={destination_url}">'
                                   f'<title>{label}</title><a href="{destination_url}">{label}</a></html>\n')
                    # Keep the old chooser URL for bookmarks.
                    links = "\n".join(f'<li><a lang="{code}" href="{homes[code]}">'
                                      f'{escape(labels["name"])}</a></li>' for code, labels in locales.items())
                    label = escape(locale["languages"])
                    write_text(rendered / "languages.html", f'<!doctype html><html lang="{language}"><meta charset="utf-8">'
                               f'<title>{label}</title><h1>{label}</h1><ul>{links}</ul></html>\n')
                destination = temp / target / suffix.lstrip("/")
                destination.mkdir(parents=True, exist_ok=True)
                shutil.copytree(rendered, destination, dirs_exist_ok=True)
                shutil.rmtree(rendered)
        for target in selected:
            relative, base = targets[target]
            destination = output / relative
            if target == "pages":
                (temp / target / ".nojekyll").touch()
            if destination.exists():
                shutil.rmtree(destination)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(temp / target, destination)
            print(f"{target}: {destination} (base {base or '/'})", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["all", "pages", "sites"], default="all")
    parser.add_argument("--pages-base", help="Override the GitHub Pages base path; use an empty string for a root site")
    parser.add_argument("--demo-zip", type=Path, default=ROOT / "dist/education" / ZIP_NAME)
    parser.add_argument("--include-preview-locales", action="store_true", help="Include incomplete guides in a local preview.")
    build(parser.parse_args())
