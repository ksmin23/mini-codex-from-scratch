"""Small, explicit Codex-compatible configuration subset; never echo raw values."""
from dataclasses import dataclass, asdict
from pathlib import Path
import os
import re
import tomllib

ROOT = Path(__file__).resolve().parents[3]


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    model: str = 'gpt-6-astra'
    request_timeout_seconds: float = 45

    def public(self):
        return asdict(self)


def load_settings(path, model=None, timeout=None, env=None):
    env = os.environ if env is None else env
    try:
        data = tomllib.loads(path.read_text()) if path.exists() else {}
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        # TOML parser messages can quote user values. Only expose safe position data.
        position = re.search(r'\(at line (\d+), column (\d+)\)', str(exc))
        location = f' (line {position[1]}, column {position[2]})' if position else ''
        raise ConfigError(f'{path}: invalid TOML or unreadable file' + location) from None
    if set(data) - {'model', 'mini_codex'}:
        raise ConfigError(f'{path}: unsupported top-level setting')
    mini = data.get('mini_codex', {})
    if not isinstance(mini, dict) or set(mini) - {'request_timeout_seconds'}:
        raise ConfigError(f'{path}: mini_codex: unsupported setting or table type')
    # Validate file values even when a higher-precedence source overrides them.
    def checked(m, t):
        if not isinstance(m, str) or not m.strip() or len(m) > 128:
            raise ConfigError(f'{path}: model: expected a nonempty model ID (max 128 characters)')
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= 3600:
            raise ConfigError(f'{path}: mini_codex.request_timeout_seconds: expected number in (0, 3600]')
        return Settings(m, t)
    base = checked(data.get('model', Settings.model),
                   mini.get('request_timeout_seconds', Settings.request_timeout_seconds))
    t = timeout if timeout is not None else env.get('MINI_CODEX_REQUEST_TIMEOUT_SECONDS', base.request_timeout_seconds)
    try:
        if isinstance(t, str):
            t = float(t)
    except ValueError:
        raise ConfigError(f'{path}: mini_codex.request_timeout_seconds: invalid numeric override') from None
    return checked(model if model is not None else env.get('MINI_CODEX_MODEL', base.model), t)


def api_key():
    from dotenv import dotenv_values
    return os.environ.get('OPENAI_API_KEY') or dotenv_values(ROOT / '.env.local').get('OPENAI_API_KEY')
