"""Sidecar Scrapling fetch runner.

Input JSON is read from stdin so the Streamlit app can stay on Python 3.9 while
this script runs under a Python 3.10+ environment with Scrapling installed.
"""
from __future__ import annotations

import json
import ipaddress
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse


@dataclass
class SimpleResponse:
    status: int
    body: bytes
    url: str
    reason: str = ""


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


def _response_html(response: Any) -> str:
    body = getattr(response, "body", b"") or b""
    if isinstance(body, bytes):
        return body.decode(getattr(response, "encoding", None) or "utf-8", errors="replace")
    if body:
        return str(body)
    text_attr = getattr(response, "text", "")
    return text_attr() if callable(text_attr) else str(text_attr or "")


def _selector_config(profile: Dict[str, Any]) -> Dict[str, Any]:
    config: Dict[str, Any] = {"adaptive": True}
    if profile.get("adaptive_domain"):
        config["adaptive_domain"] = profile["adaptive_domain"]
    return config


def _fetch_with_chrome_fallback(fetcher: Any, url: str, kwargs: Dict[str, Any], real_chrome: bool) -> Any:
    try:
        return fetcher.fetch(url, **kwargs)
    except Exception:
        if not real_chrome:
            return _plain_playwright_fetch(url, kwargs)
        retry_kwargs = dict(kwargs)
        retry_kwargs["real_chrome"] = False
        try:
            return fetcher.fetch(url, **retry_kwargs)
        except Exception:
            return _plain_playwright_fetch(url, kwargs)


def _plain_playwright_fetch(url: str, kwargs: Dict[str, Any]) -> SimpleResponse:
    from playwright.sync_api import sync_playwright

    executable_path = ""
    chrome_path = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if chrome_path.exists():
        executable_path = str(chrome_path)

    with sync_playwright() as playwright:
        launch_args: Dict[str, Any] = {"headless": True}
        if executable_path:
            launch_args["executable_path"] = executable_path
        browser = playwright.chromium.launch(**launch_args)
        context = browser.new_context(
            extra_http_headers=kwargs.get("extra_headers") or {},
            ignore_https_errors=True,
        )
        page = context.new_page()
        wait_until = "networkidle" if kwargs.get("network_idle") else "domcontentloaded"
        response = page.goto(url, wait_until=wait_until, timeout=int(kwargs.get("timeout") or 60000))
        wait_selector = kwargs.get("wait_selector")
        if wait_selector:
            page.wait_for_selector(wait_selector, timeout=int(kwargs.get("timeout") or 60000))
        html = page.content()
        final_url = page.url
        status = response.status if response else 0
        browser.close()
        return SimpleResponse(status=status, body=html.encode("utf-8"), url=final_url, reason="plain-playwright-fallback")


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    url = payload["url"]
    if not _is_safe_url(url):
        print(json.dumps({
            "status": 0,
            "html": "",
            "url": url,
            "mode": payload.get("mode") or "static",
            "reason": "unsafe-url",
        }))
        return 0
    mode = payload.get("mode") or "static"
    profile = payload.get("profile") or {}

    from scrapling.fetchers import Fetcher, DynamicFetcher, StealthyFetcher

    if mode == "static":
        response = Fetcher.get(
            url,
            headers=profile.get("headers") or None,
            stealthy_headers=True,
            impersonate="chrome",
            timeout=max(1, int((profile.get("timeout_ms") or 60000) / 1000)),
            retries=2,
            retry_delay=1,
            selector_config=_selector_config(profile),
        )
    elif mode == "dynamic":
        real_chrome = bool(profile.get("real_chrome", True))
        response = _fetch_with_chrome_fallback(
            DynamicFetcher,
            url,
            {
                "headless": True,
                "real_chrome": real_chrome,
                "disable_resources": bool(profile.get("disable_resources", True)),
                "network_idle": bool(profile.get("network_idle", True)),
                "timeout": int(profile.get("timeout_ms") or 60000),
                "wait_selector": profile.get("wait_selector") or None,
                "extra_headers": profile.get("headers") or None,
                "block_ads": True,
                "selector_config": _selector_config(profile),
            },
            real_chrome,
        )
    elif mode == "stealth":
        real_chrome = bool(profile.get("real_chrome", True))
        response = _fetch_with_chrome_fallback(
            StealthyFetcher,
            url,
            {
                "headless": True,
                "real_chrome": real_chrome,
                "disable_resources": bool(profile.get("disable_resources", True)),
                "network_idle": bool(profile.get("network_idle", True)),
                "timeout": max(int(profile.get("timeout_ms") or 60000), 60000),
                "wait_selector": profile.get("wait_selector") or None,
                "extra_headers": profile.get("headers") or None,
                "solve_cloudflare": bool(profile.get("solve_cloudflare", True)),
                "block_webrtc": bool(profile.get("block_webrtc", True)),
                "hide_canvas": bool(profile.get("hide_canvas", False)),
                "allow_webgl": bool(profile.get("allow_webgl", True)),
                "block_ads": True,
                "selector_config": _selector_config(profile),
            },
            real_chrome,
        )
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    print(json.dumps({
        "status": int(getattr(response, "status", 0) or 0),
        "html": _response_html(response),
        "url": str(getattr(response, "url", "") or url),
        "mode": mode,
        "reason": str(getattr(response, "reason", "") or ""),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
