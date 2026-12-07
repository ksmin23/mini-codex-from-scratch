"""Small, explicit Codex-compatible configuration subset; never echo raw values."""
from dataclasses import dataclass, asdict
from pathlib import Path
import os
import re
import tomllib
from .options import validate_options

ROOT = Path(__file__).resolve().parents[3]


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    model: str = 'gpt-6-astra'
    request_timeout_seconds: float = 45
    model_reasoning_effort: str | None = None
    service_tier: str = 'auto'
    sqlite_home: str = str(Path.home() / '.mini-codex')

    approval_policy: str = "on-request"
    approvals_reviewer: str = "auto_review"
    compaction_async: bool = True
    execution_environment: str = "openai_hosted"

    def public(self):
        return asdict(self)


def load_settings(path, model=None, timeout=None, env=None, effort=None, tier=None, sqlite_home=None):
    env = os.environ if env is None else env
    try:
        data = tomllib.loads(path.read_text()) if path.exists() else {}
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        # TOML parser messages can quote user values. Only expose safe position data.
        position = re.search(r'\(at line (\d+), column (\d+)\)', str(exc))
        location = f' (line {position[1]}, column {position[2]})' if position else ''
        raise ConfigError(f'{path}: invalid TOML or unreadable file' + location) from None
    if set(data) - {'model', 'model_reasoning_effort', 'service_tier', 'sqlite_home', 'mini_codex', 'approval_policy', 'approvals_reviewer'}:
        raise ConfigError(f'{path}: unsupported top-level setting')
    if data.get('approval_policy','on-request')!='on-request' or data.get('approvals_reviewer','auto_review')!='auto_review':
        raise ConfigError(f'{path}: only approval_policy=on-request and approvals_reviewer=auto_review are supported')
    mini = data.get('mini_codex', {})
    if not isinstance(mini, dict) or set(mini) - {'request_timeout_seconds', 'compaction', 'execution'}:
        raise ConfigError(f'{path}: mini_codex: unsupported setting or table type')
    execution = mini.get('execution', {})
    if not isinstance(execution, dict) or set(execution)-{'environment'} or execution.get('environment','openai_hosted') != 'openai_hosted':
        raise ConfigError(f'{path}: mini_codex.execution.environment: only openai_hosted is supported')
    compaction = mini.get('compaction', {})
    if not isinstance(compaction, dict) or set(compaction) - {'async'} or type(compaction.get('async', True)) is not bool:
        raise ConfigError(f'{path}: mini_codex.compaction.async: expected boolean; unknown keys are unsupported')
    # Validate file values even when a higher-precedence source overrides them.
    def checked(m, t, e, tier, home):
        if not isinstance(home, str) or not home.strip() or "\x00" in home:
            raise ConfigError(f'{path}: sqlite_home: expected a nonempty directory path')
        try:
            validate_options(m, e, tier)
        except ValueError as exc:
            raise ConfigError(f'{path}: {exc}') from None
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= 3600:
            raise ConfigError(f'{path}: mini_codex.request_timeout_seconds: expected number in (0, 3600]')
        return Settings(m, t, e, tier, str(Path(home).expanduser().absolute()), compaction_async=compaction.get('async', True))
    base = checked(data.get('model', Settings.model),
                   mini.get('request_timeout_seconds', Settings.request_timeout_seconds),
                   data.get('model_reasoning_effort'), data.get('service_tier', 'auto'), data.get('sqlite_home', Settings.sqlite_home))
    t = timeout if timeout is not None else env.get('MINI_CODEX_REQUEST_TIMEOUT_SECONDS', base.request_timeout_seconds)
    try:
        if isinstance(t, str):
            t = float(t)
    except ValueError:
        raise ConfigError(f'{path}: mini_codex.request_timeout_seconds: invalid numeric override') from None
    return checked(model if model is not None else env.get('MINI_CODEX_MODEL', base.model), t,
                   effort if effort is not None else env.get('MINI_CODEX_REASONING_EFFORT', base.model_reasoning_effort),
                   tier if tier is not None else env.get('MINI_CODEX_SERVICE_TIER', base.service_tier),
                   sqlite_home if sqlite_home is not None else env.get('MINI_CODEX_SQLITE_HOME', base.sqlite_home))


def api_key():
    from dotenv import dotenv_values
    return os.environ.get('OPENAI_API_KEY') or dotenv_values(ROOT / '.env.local').get('OPENAI_API_KEY')
