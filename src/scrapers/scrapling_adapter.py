"""Optional Scrapling integration for the music crawlers.

The main app currently runs on Python 3.9, while Scrapling requires Python
3.10+. This adapter keeps the dependency optional: when Scrapling is installed
in a compatible runtime it becomes an engine, otherwise callers receive a
structured failure and fall back to curl_cffi/httpx.
"""
from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional
from urllib.parse import urlparse

from loguru import logger


BLOCKED_MARKERS = [
    "just a moment",
    "cf-turnstile",
    "cloudflare ray id",
    "attention required",
    "verify you are human",
    "checking your browser",
    "enable javascript and cookies",
    "hcaptcha challenge",
    "recaptcha challenge",
    "g-recaptcha-response",
    "captcha challenge",
]


@dataclass
class ScraplingRequestProfile:
    """Request settings distilled from Scrapling's fetcher model."""

    headers: Dict[str, str] = field(default_factory=dict)
    wait_selector: str = ""
    timeout_ms: int = 60000
    disable_resources: bool = True
    network_idle: bool = True
    real_chrome: bool = True
    adaptive_domain: str = ""
    solve_cloudflare: bool = True
    block_webrtc: bool = True
    hide_canvas: bool = False
    allow_webgl: bool = True

    @property
    def timeout_seconds(self) -> int:
        return max(1, int(self.timeout_ms / 1000))


@dataclass
class ScraplingFetchResult:
    """Normalized result returned by Scrapling fetchers."""

    status: int = 0
    html: str = ""
    url: str = ""
    mode: str = ""
    reason: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= int(self.status or 0) < 400 and bool((self.html or "").strip()) and not self.is_blocked

    @property
    def is_blocked(self) -> bool:
        status = int(self.status or 0)
        if status in {401, 403, 407, 429, 503}:
            return True
        lowered = (self.html or "").lower()
        return any(marker in lowered for marker in BLOCKED_MARKERS)


def _default_importer() -> Any:
    from scrapling.fetchers import Fetcher, DynamicFetcher, StealthyFetcher

    return {
        "Fetcher": Fetcher,
        "DynamicFetcher": DynamicFetcher,
        "StealthyFetcher": StealthyFetcher,
    }


def _response_to_result(response: Any, mode: str) -> ScraplingFetchResult:
    body = getattr(response, "body", b"") or b""
    if isinstance(body, bytes):
        html = body.decode(getattr(response, "encoding", None) or "utf-8", errors="replace")
    else:
        html = str(body)

    if not html and hasattr(response, "text"):
        text_attr = getattr(response, "text")
        html = text_attr() if callable(text_attr) else str(text_attr)

    return ScraplingFetchResult(
        status=int(getattr(response, "status", 0) or 0),
        html=html,
        url=str(getattr(response, "url", "") or ""),
        mode=mode,
        reason=str(getattr(response, "reason", "") or ""),
    )


def _is_safe_url(url: str) -> bool:
    parsed = urlparse(url or "")
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".localhost") or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast)


class ScraplingClient:
    """Small facade over Scrapling's static, dynamic, and stealth fetchers."""

    def __init__(self, importer: Optional[Callable[[], Any]] = None):
        self._importer = importer or _default_importer
        self._fetchers: Optional[Any] = None
        self._unavailable_reason = ""

    def _load(self) -> Optional[Any]:
        if self._fetchers is not None:
            return self._fetchers
        if self._unavailable_reason:
            return None
        try:
            self._fetchers = self._importer()
            return self._fetchers
        except Exception as exc:
            self._unavailable_reason = f"Scrapling unavailable: {exc}"
            logger.warning(f"[Scrapling] {self._unavailable_reason}")
            return None

    def _sidecar_python(self) -> str:
        configured = os.getenv("SCRAPLING_PYTHON", "").strip()
        if configured:
            return configured
        project_root = Path(__file__).resolve().parents[2]
        candidates = (
            project_root / ".scrapling-venv" / "Scripts" / "python.exe",
            project_root / ".scrapling-venv" / "bin" / "python",
            project_root / ".venv" / "Scripts" / "python.exe",
            project_root / ".venv" / "bin" / "python",
        )
        return next((str(candidate) for candidate in candidates if candidate.exists()), "")

    def _run_sidecar(self, url: str, mode: str, profile: ScraplingRequestProfile) -> ScraplingFetchResult:
        python_bin = self._sidecar_python()
        if not python_bin:
            return ScraplingFetchResult(status=0, html="", mode=mode, reason=self._unavailable_reason)

        script_path = Path(__file__).resolve().parents[2] / "scripts" / "scrapling_fetcher.py"
        payload = {
            "url": url,
            "mode": mode,
            "profile": {
                "headers": profile.headers,
                "wait_selector": profile.wait_selector,
                "timeout_ms": profile.timeout_ms,
                "disable_resources": profile.disable_resources,
                "network_idle": profile.network_idle,
                "real_chrome": profile.real_chrome,
                "adaptive_domain": profile.adaptive_domain,
                "solve_cloudflare": profile.solve_cloudflare,
                "block_webrtc": profile.block_webrtc,
                "hide_canvas": profile.hide_canvas,
                "allow_webgl": profile.allow_webgl,
            },
        }
        try:
            completed = subprocess.run(
                [python_bin, str(script_path)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                timeout=max(10, int(profile.timeout_ms / 1000) + 15),
                check=False,
            )
            if completed.returncode != 0:
                reason = (completed.stderr or completed.stdout or "").strip()
                return ScraplingFetchResult(status=0, html="", mode=mode, reason=reason)
            data = json.loads(completed.stdout or "{}")
            return ScraplingFetchResult(
                status=int(data.get("status") or 0),
                html=data.get("html") or "",
                url=data.get("url") or url,
                mode=data.get("mode") or mode,
                reason=data.get("reason") or "",
            )
        except Exception as exc:
            return ScraplingFetchResult(status=0, html="", mode=mode, reason=str(exc))

    async def fetch(
        self,
        url: str,
        *,
        engine: str = "scrapling",
        profile: Optional[ScraplingRequestProfile] = None,
    ) -> ScraplingFetchResult:
        profile = profile or ScraplingRequestProfile()
        normalized = (engine or "scrapling").strip().lower()
        if not _is_safe_url(url):
            return ScraplingFetchResult(status=0, html="", url=url, mode=normalized, reason="unsafe-url")

        if normalized in {"auto", "scrapling_auto"}:
            return await self.fetch_auto(url, profile)
        if normalized in {"scrapling", "scrapling_static"}:
            result = await asyncio.to_thread(self._fetch_static, url, profile)
            result.mode = result.mode or "static"
            return result
        if normalized in {"scrapling_dynamic", "dynamic"}:
            result = await asyncio.to_thread(self._fetch_dynamic, url, profile)
            result.mode = result.mode or "dynamic"
            return result
        if normalized in {"scrapling_stealth", "stealth", "stealthy"}:
            result = await asyncio.to_thread(self._fetch_stealth, url, profile)
            result.mode = result.mode or "stealth"
            return result
        return ScraplingFetchResult(status=0, html="", mode=normalized, reason=f"Unsupported Scrapling engine: {engine}")

    async def fetch_auto(self, url: str, profile: Optional[ScraplingRequestProfile] = None) -> ScraplingFetchResult:
        profile = profile or ScraplingRequestProfile()
        if not _is_safe_url(url):
            return ScraplingFetchResult(status=0, html="", url=url, mode="auto", reason="unsafe-url")
        last_result = ScraplingFetchResult(status=0, html="", mode="auto", reason="not attempted")
        for mode, fetcher in [
            ("static", self._fetch_static),
            ("dynamic", self._fetch_dynamic),
            ("stealth", self._fetch_stealth),
        ]:
            result = await asyncio.to_thread(fetcher, url, profile)
            result.mode = mode
            last_result = result
            if result.ok:
                return result
        return last_result

    def _selector_config(self, profile: ScraplingRequestProfile) -> Dict[str, Any]:
        config: Dict[str, Any] = {"adaptive": True}
        if profile.adaptive_domain:
            config["adaptive_domain"] = profile.adaptive_domain
        return config

    def _fetch_static(self, url: str, profile: ScraplingRequestProfile) -> ScraplingFetchResult:
        fetchers = self._load()
        if not fetchers:
            return self._run_sidecar(url, "static", profile)

        try:
            response = fetchers["Fetcher"].get(
                url,
                headers=profile.headers or None,
                stealthy_headers=True,
                impersonate="chrome",
                timeout=profile.timeout_seconds,
                retries=2,
                retry_delay=1,
                selector_config=self._selector_config(profile),
            )
            return _response_to_result(response, "static")
        except Exception as exc:
            return ScraplingFetchResult(status=0, html="", mode="static", reason=str(exc))

    def _fetch_dynamic(self, url: str, profile: ScraplingRequestProfile) -> ScraplingFetchResult:
        fetchers = self._load()
        if not fetchers:
            return self._run_sidecar(url, "dynamic", profile)

        try:
            response = fetchers["DynamicFetcher"].fetch(
                url,
                headless=True,
                real_chrome=profile.real_chrome,
                disable_resources=profile.disable_resources,
                network_idle=profile.network_idle,
                timeout=profile.timeout_ms,
                wait_selector=profile.wait_selector or None,
                extra_headers=profile.headers or None,
                block_ads=True,
                selector_config=self._selector_config(profile),
            )
            return _response_to_result(response, "dynamic")
        except Exception as exc:
            return ScraplingFetchResult(status=0, html="", mode="dynamic", reason=str(exc))

    def _fetch_stealth(self, url: str, profile: ScraplingRequestProfile) -> ScraplingFetchResult:
        fetchers = self._load()
        if not fetchers:
            return self._run_sidecar(url, "stealth", profile)

        try:
            response = fetchers["StealthyFetcher"].fetch(
                url,
                headless=True,
                real_chrome=profile.real_chrome,
                disable_resources=profile.disable_resources,
                network_idle=profile.network_idle,
                timeout=max(profile.timeout_ms, 60000),
                wait_selector=profile.wait_selector or None,
                extra_headers=profile.headers or None,
                solve_cloudflare=profile.solve_cloudflare,
                block_webrtc=profile.block_webrtc,
                hide_canvas=profile.hide_canvas,
                allow_webgl=profile.allow_webgl,
                block_ads=True,
                selector_config=self._selector_config(profile),
            )
            return _response_to_result(response, "stealth")
        except Exception as exc:
            return ScraplingFetchResult(status=0, html="", mode="stealth", reason=str(exc))
