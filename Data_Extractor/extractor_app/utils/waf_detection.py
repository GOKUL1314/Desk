"""Shared WAF / cloud-IP anti-bot response detection helpers."""

from __future__ import annotations

from typing import Mapping


def detect_waf_block(
    status_code: int,
    headers: Mapping[str, str] | None = None,
    body: str = "",
) -> str | None:
    """Returns a clear diagnostic when a response indicates a WAF or cloud-IP anti-bot block."""
    lower_headers = {str(k).lower(): str(v).lower() for k, v in (headers or {}).items()}
    server = lower_headers.get("server", "")
    body_low = (body or "")[:4000].lower()

    if lower_headers.get("x-amzn-waf-action") or (
        status_code in (202, 403, 405)
        and (
            "awswaf" in body_low
            or "aws-waf" in body_low
            or ("cloudfront" in server and status_code == 405)
        )
    ):
        return (
            f"Blocked by AWS WAF / anti-bot protection (HTTP {status_code} — "
            "often blocks cloud/GCP IPs; use an official API or .ics/RSS/JSON feed)"
        )

    if lower_headers.get("cf-mitigated") == "challenge" or (
        status_code in (403, 503)
        and (
            "cloudflare" in server
            and any(
                marker in body_low
                for marker in (
                    "just a moment",
                    "cf-browser-verification",
                    "challenge-running",
                    "turnstile",
                    "attention required",
                    "verify you are human",
                )
            )
        )
    ):
        return (
            f"Blocked by Cloudflare anti-bot protection (HTTP {status_code} — "
            "often blocks cloud/GCP IPs; use an official API or .ics/RSS/JSON feed)"
        )

    if status_code in (403, 405) and (
        "x-datadome" in lower_headers
        or "datadome" in body_low
        or "perimeterx" in body_low
        or "px-captcha" in body_low
    ):
        return (
            f"Blocked by website WAF / anti-bot protection (HTTP {status_code} — "
            "often blocks cloud/GCP IPs; use an official API or .ics/RSS/JSON feed)"
        )

    if status_code == 405:
        return (
            "Blocked by website WAF / Method Not Allowed (HTTP 405 — "
            "often blocks cloud/GCP IPs; use an official API or .ics/RSS/JSON feed)"
        )

    return None


def is_waf_block_message(message: str | None) -> bool:
    """Returns True when an error string describes a WAF/cloud-IP anti-bot block."""
    low = (message or "").lower()
    return (
        "blocked by " in low
        and ("waf" in low or "anti-bot" in low)
    ) or "http 405" in low
