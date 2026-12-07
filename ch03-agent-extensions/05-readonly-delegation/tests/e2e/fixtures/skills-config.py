"""Build local fixture TOML with an absolute Skill path."""

import json
from pathlib import Path

fixture_dir = Path(__file__).resolve().parent
root = fixture_dir.parents[2]
skill = root / "examples/skills/docs-research/SKILL.md"
assert skill.is_file()
print((fixture_dir / "mcp.toml").read_text().rstrip())
print("\n[[skills.config]]")
print("path = " + json.dumps(str(skill), ensure_ascii=False))
print("enabled = true")
