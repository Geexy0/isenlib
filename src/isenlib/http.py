"""Throttled HTTP session + optional public-DNS workaround for isen-ouest.fr."""

from __future__ import annotations

import random
import socket
import subprocess
import time
from typing import Any, Mapping, MutableMapping, Optional

import requests

from .config import AppConfig, HttpConfig, load_config

_DNS_PATCHED = False
_orig_getaddrinfo = socket.getaddrinfo


def ensure_public_dns(resolver: str = "1.1.1.1") -> None:
    """Patch socket.getaddrinfo for *.isen-ouest.fr using a public resolver."""
    global _DNS_PATCHED
    if _DNS_PATCHED:
        return

    cache: dict[str, str] = {}

    def resolve(host: str) -> str:
        if host in cache:
            return cache[host]
        out = subprocess.check_output(
            ["dig", f"@{resolver}", "+short", host], text=True
        ).splitlines()
        for line in reversed(out):
            line = line.strip()
            if line.count(".") == 3 and all(p.isdigit() for p in line.split(".")):
                cache[host] = line
                return line
        raise RuntimeError(f"No A record for {host} via {resolver}: {out}")

    def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        if isinstance(host, str) and host.endswith("isen-ouest.fr"):
            ip = resolve(host)
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, int(port)))]
        return _orig_getaddrinfo(host, port, family, type, proto, flags)

    socket.getaddrinfo = getaddrinfo  # type: ignore[assignment]
    _DNS_PATCHED = True


class ThrottledSession(requests.Session):
    """requests.Session that sleeps before each request and retries soft failures."""

    def __init__(self, http: HttpConfig) -> None:
        super().__init__()
        self.http = http
        self.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) "
                    "Gecko/20100101 Firefox/128.0"
                )
            }
        )

    def _cooldown(self) -> None:
        lo = min(self.http.min_delay_seconds, self.http.max_delay_seconds)
        hi = max(self.http.min_delay_seconds, self.http.max_delay_seconds)
        time.sleep(random.uniform(lo, hi))

    def request(  # type: ignore[override]
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> requests.Response:
        kwargs.setdefault("timeout", self.http.timeout_seconds)
        last_exc: Optional[BaseException] = None
        for attempt in range(self.http.max_retries + 1):
            self._cooldown()
            try:
                resp = super().request(method, url, **kwargs)
            except requests.RequestException as exc:
                last_exc = exc
                self._backoff(attempt)
                continue

            if resp.status_code in (429, 502, 503, 504):
                last_exc = RuntimeError(f"HTTP {resp.status_code} for {url}")
                self._backoff(attempt)
                continue
            # 500s on JSF posts are often bad ViewState — don't hammer retries.
            if resp.status_code == 500:
                if attempt >= min(2, self.http.max_retries):
                    raise RuntimeError(f"HTTP 500 for {url}")
                last_exc = RuntimeError(f"HTTP 500 for {url}")
                self._backoff(attempt)
                continue
            return resp

        if last_exc:
            raise last_exc
        raise RuntimeError(f"Failed request to {url}")

    def _backoff(self, attempt: int) -> None:
        delay = self.http.backoff_base_seconds * (2**attempt) + random.uniform(0, 1.5)
        time.sleep(delay)


def build_session(config: Optional[AppConfig] = None) -> ThrottledSession:
    cfg = config or load_config()
    if cfg.dns.use_public_resolver:
        ensure_public_dns(cfg.dns.resolver)
    return ThrottledSession(cfg.http)
