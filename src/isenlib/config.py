"""Load config.toml and optional env file with credentials."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import resources
from pathlib import Path
from typing import Optional

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore


def work_root() -> Path:
    """Directory used for relative cache/dumps paths (usually cwd)."""
    return Path.cwd()


def _package_default_config() -> Path:
    return Path(str(resources.files("isenlib").joinpath("default_config.toml")))


def _read_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass
class HttpConfig:
    min_delay_seconds: float = 0.5
    max_delay_seconds: float = 1.0
    backoff_base_seconds: float = 4.0
    max_retries: int = 3
    timeout_seconds: float = 30.0


@dataclass
class DnsConfig:
    use_public_resolver: bool = True
    resolver: str = "1.1.1.1"


@dataclass
class DumpConfig:
    cache_dir: str = "cache"
    output_dir: str = "dumps"
    skip_cached: bool = False
    include_old: bool = False
    # Fenêtre glissante autour d’aujourd’hui (jj-mm-aaaa calculés à l’exécution).
    days_before: int = 14
    days_after: int = 14


def resolve_dump_window(
    dump: DumpConfig, *, today: Optional[date] = None
) -> tuple[str, str]:
    """Retourne (start, end) en jj-mm-aaaa : today-days_before .. today+days_after."""
    ref = today or date.today()
    before = max(int(dump.days_before), 0)
    after = max(int(dump.days_after), 0)
    start = ref - timedelta(days=before)
    end = ref + timedelta(days=after)
    return start.strftime("%d-%m-%Y"), end.strftime("%d-%m-%Y")


@dataclass
class SchoolReportsConfig:
    download_dir: str = "reports"


@dataclass
class AppConfig:
    http: HttpConfig = field(default_factory=HttpConfig)
    dns: DnsConfig = field(default_factory=DnsConfig)
    dump: DumpConfig = field(default_factory=DumpConfig)
    school_reports: SchoolReportsConfig = field(default_factory=SchoolReportsConfig)
    root: Path = field(default_factory=work_root)

    def cache_path(self) -> Path:
        p = Path(self.dump.cache_dir)
        return p if p.is_absolute() else self.root / p

    def output_path(self) -> Path:
        p = Path(self.dump.output_dir)
        return p if p.is_absolute() else self.root / p

    def reports_path(self) -> Path:
        p = Path(self.school_reports.download_dir)
        return p if p.is_absolute() else self.root / p


def _dump_day_span(dump: dict, key: str) -> int:
    """Lit days_before/days_after ; repli sur default_range_days (anciens configs)."""
    if key in dump and dump[key] is not None:
        return int(dump[key])
    if "default_range_days" in dump and dump["default_range_days"] is not None:
        return int(dump["default_range_days"])
    return 14


def _resolve_config_path(config_path: Optional[Path] = None) -> Path:
    if config_path is not None:
        return Path(config_path)
    env = os.environ.get("ISENLIB_CONFIG")
    if env:
        return Path(env)
    cwd_cfg = Path.cwd() / "config.toml"
    if cwd_cfg.is_file():
        return cwd_cfg
    xdg = Path.home() / ".config" / "isenlib" / "config.toml"
    if xdg.is_file():
        return xdg
    return _package_default_config()


def load_config(config_path: Optional[Path] = None) -> AppConfig:
    """Load config from path, ISENLIB_CONFIG, ./config.toml, ~/.config/isenlib, or defaults."""
    path = _resolve_config_path(config_path)
    data: dict = {}
    if path.is_file():
        with path.open("rb") as f:
            data = tomllib.load(f)

    root = work_root()
    env_name = (data.get("paths") or {}).get("env_file", ".env")
    env_path = Path(env_name)
    if not env_path.is_absolute():
        env_path = root / env_path
    _read_env_file(env_path)
    # also accept .env.local if present (dev convenience)
    local_env = root / ".env.local"
    if local_env != env_path:
        _read_env_file(local_env)

    http = data.get("http") or {}
    dns = data.get("dns") or {}
    dump = data.get("dump") or {}
    reports = data.get("school_reports") or {}

    return AppConfig(
        http=HttpConfig(
            min_delay_seconds=float(http.get("min_delay_seconds", 0.5)),
            max_delay_seconds=float(http.get("max_delay_seconds", 1.0)),
            backoff_base_seconds=float(http.get("backoff_base_seconds", 4.0)),
            max_retries=int(http.get("max_retries", 3)),
            timeout_seconds=float(http.get("timeout_seconds", 30.0)),
        ),
        dns=DnsConfig(
            use_public_resolver=bool(dns.get("use_public_resolver", True)),
            resolver=str(dns.get("resolver", "1.1.1.1")),
        ),
        dump=DumpConfig(
            cache_dir=str(dump.get("cache_dir", "cache")),
            output_dir=str(dump.get("output_dir", "dumps")),
            skip_cached=bool(dump.get("skip_cached", False)),
            include_old=bool(dump.get("include_old", False)),
            days_before=_dump_day_span(dump, "days_before"),
            days_after=_dump_day_span(dump, "days_after"),
        ),
        school_reports=SchoolReportsConfig(
            download_dir=str(reports.get("download_dir", "reports")),
        ),
        root=root,
    )
