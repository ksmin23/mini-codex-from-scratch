"""Launch the bundled Mini-Codex fixture on loopback."""

import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
WEB_PORT, API_PORT = 1420, 8765


def check_platform():
    if sys.version_info[:2] != (3, 12) or platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError("이 ZIP은 Apple Silicon macOS의 Python 3.12가 필요합니다.")


def check_ports():
    for port in (WEB_PORT, API_PORT):
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
            except OSError as exc:
                raise RuntimeError(f"{HOST}:{port} 포트를 이미 사용 중입니다.") from exc


def wait_until_ready(process, url, *, fixture=False):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"서버가 시작 중 종료됐습니다. {url}")
        try:
            with client.open(url, timeout=1) as response:
                if fixture:
                    health = json.load(response)
                    if health.get("mode") != "fixture" or health.get("error"):
                        raise RuntimeError("백엔드 fixture 설정을 확인하세요.")
                return
        except urllib.error.URLError:
            time.sleep(0.2)
    raise RuntimeError(f"서버 준비 시간이 초과됐습니다. {url}")


def stop_processes(processes):
    for process in reversed(processes):
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    check_platform()
    check_ports()
    env = {k: v for k, v in os.environ.items()
           if k != "OPENAI_API_KEY" and not k.startswith(("MINI_CODEX_", "PYTHON", "PIP_"))}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory(prefix="mini-codex-demo-") as temporary:
        work = Path(temporary).resolve()
        venv = work / "venv"
        subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)], env=env, check=True)
        python = venv / "bin/python"
        subprocess.run([str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                        "install", "--quiet", "--no-index", "--no-deps", "--only-binary=:all:",
                        "--find-links", str(ROOT / "wheelhouse"), "-r", str(ROOT / "requirements-fixture.txt")],
                       env=env, check=True)
        config = work / "fixture.toml"
        skill = ROOT / "examples/skills/docs-research/SKILL.md"
        config.write_text(
            (ROOT / "fixtures/mcp.toml").read_text(encoding="utf-8")
            + "\n[[skills.config]]\npath = "
            + json.dumps(str(skill), ensure_ascii=False)
            + "\nenabled = true\n", encoding="utf-8"
        )
        workspace = work / "demo-api"
        shutil.copytree(ROOT / "examples/workspace/demo-api", workspace)

        processes = []
        try:
            backend = subprocess.Popen(
                [str(python), "backend/src/mini_codex_backend/server.py", "--fixture",
                 "--config", str(config), "--sqlite-home", str(work / "db"),
                 "--workspace-fixture-root", str(workspace)],
                cwd=ROOT, env=env, start_new_session=True,
            )
            processes.append(backend)
            wait_until_ready(backend, f"http://{HOST}:{API_PORT}/api/health", fixture=True)
            web = subprocess.Popen(
                [str(python), "-m", "http.server", str(WEB_PORT), "--bind", HOST, "--directory", str(ROOT / "web")],
                cwd=ROOT, env=env, start_new_session=True,
            )
            processes.append(web)
            url = f"http://{HOST}:{WEB_PORT}/"
            wait_until_ready(web, url)
            print(f"\nMini-Codex 실행 중 · {url}\n종료하려면 Ctrl+C를 누르세요.\n", flush=True)
            while all(process.poll() is None for process in processes):
                time.sleep(0.25)
            raise RuntimeError("실습 서버가 예기치 않게 종료됐습니다.")
        finally:
            stop_processes(processes)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
