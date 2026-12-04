"""SSRF-safe hybrid listing page fetcher using httpx fast-path and shared Playwright Chromium."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from typing import Any, Dict, List, Tuple
from urllib.parse import urljoin

import httpx

from extractor_app.config import LISTING_TIMEOUT_SECONDS, MAX_SCROLLS, USER_AGENT
from extractor_app.utils.html import make_soup
from extractor_app.utils.logger import logger
from extractor_app.utils.url_safety import UnsafeURLError, validate_url

_IGNORED_API_URL_SUBSTRINGS = (
    "insights/events",
    "challenge-platform",
    "analytics",
    "telemetry",
    "sentry",
    "segment",
    "gtag",
    "doubleclick",
    "facebook.com",
    "mixpanel",
    "amplitude",
    "posthog",
)


def _needs_playwright(url: str, html: str) -> bool:
    """Detects whether a web page requires headless browser rendering."""
    url_lower = url.lower()
    if any(k in url_lower for k in ("lu.ma", "luma.com", "eventbrite", "meetup")):
        return True

    if not html or len(html.strip()) < 500:
        return True

    lower = html.lower()
    spa_markers = (
        "enable javascript",
        "you need to enable javascript",
        'id="__next"',
        'id="root"',
        'id="app"',
        "data-reactroot",
        "timeline-section",
    )
    if any(m in lower for m in spa_markers):
        soup = make_soup(html)
        if len(soup.get_text().strip()) < 1200:
            return True

    return False


def _fetch_httpx(url: str) -> Tuple[bool, str]:
    """SSRF-safe fast-path HTTP GET request with manual redirect validation."""
    try:
        current_url = validate_url(url)
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        with httpx.Client(timeout=12.0, follow_redirects=False, headers=headers) as client:
            for _ in range(6):
                resp = client.get(current_url)
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        break
                    current_url = validate_url(urljoin(current_url, location))
                    continue
                resp.raise_for_status()
                return True, resp.text
        return False, "Too many redirects"
    except UnsafeURLError as exc:
        return False, f"Blocked URL: {exc}"
    except Exception as exc:
        logger.debug(f"httpx fast-path could not fetch {url}: {exc}")
        return False, str(exc)


def _is_relevant_api_payload(data: Any) -> bool:
    """Returns True if a parsed JSON response contains list/paginated event or item records."""
    if isinstance(data, list):
        return len(data) > 0 and isinstance(data[0], dict)
    if isinstance(data, dict):
        for key in ("entries", "events", "items", "results", "upcoming_events", "featured_items", "calendars", "featured_calendars"):
            val = data.get(key)
            if isinstance(val, list) and len(val) > 0:
                return True
        nested = data.get("data")
        if isinstance(nested, dict):
            for key in ("entries", "events", "items", "results", "upcoming_events", "featured_items", "calendars", "featured_calendars"):
                val = nested.get(key)
                if isinstance(val, list) and len(val) > 0:
                    return True
        elif isinstance(nested, list) and len(nested) > 0 and isinstance(nested[0], dict):
            return True
    return False


def _extract_pagination_info(data: Any) -> Tuple[bool | None, bool]:
    """Extracts `(has_more, has_next_cursor)` pagination signals from an API JSON payload."""
    if not isinstance(data, dict):
        return None, False
    containers = [data]
    nested = data.get("data")
    if isinstance(nested, dict):
        containers.append(nested)
    for container in containers:
        if "has_more" in container and isinstance(container["has_more"], bool):
            has_cursor = bool(container.get("next_cursor") or container.get("cursor"))
            return container["has_more"], has_cursor
        if container.get("next_cursor"):
            return True, True
    return None, False


def _inject_captured_api_data(
    rendered_html: str,
    payloads: List[Dict[str, Any]],
    fetch_metadata: Dict[str, Any] | None = None,
) -> str:
    """Embeds captured XHR/fetch JSON payloads and fetch audit metadata into rendered HTML."""
    scripts: List[str] = []
    if payloads:
        serialized = json.dumps(payloads, ensure_ascii=False).replace("</", "<\\/")
        scripts.append(f'<script type="application/json" id="__CAPTURED_API_DATA__">{serialized}</script>')
    if fetch_metadata:
        meta_serialized = json.dumps(fetch_metadata, ensure_ascii=False).replace("</", "<\\/")
        scripts.append(f'<script type="application/json" id="__FETCH_METADATA__">{meta_serialized}</script>')
    if not scripts:
        return rendered_html

    script_block = "".join(scripts)
    if "</body>" in rendered_html:
        return rendered_html.replace("</body>", f"{script_block}</body>", 1)
    return rendered_html + script_block


def _click_load_more_if_present(page: Any) -> bool:
    """Clicks a visible 'Load More' / 'Show More' / 'See All' pagination button if present."""
    try:
        clicked = page.evaluate("""() => {
            const pattern = /^(show|load|view|see)\\s+(\\d+\\s+)?(more|all)(\\s+[a-z0-9_-]+){0,3}(\\s*\\(\\d+\\))?\\s*\\.{0,3}$/i;
            const buttons = Array.from(document.querySelectorAll('button, a[role="button"]'));
            for (const btn of buttons) {
                const txt = (btn.innerText || '').trim().replace(/\\s+/g, ' ');
                if (!txt || txt.length > 50) continue;
                if (!pattern.test(txt)) continue;
                const rect = btn.getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0 && !btn.disabled) {
                    btn.scrollIntoView({ behavior: 'instant', block: 'center' });
                    btn.click();
                    return true;
                }
            }
            return false;
        }""")
        return bool(clicked)
    except Exception:
        return False


def _inspect_filter_tabs(page: Any) -> Dict[str, Any]:
    """Detects date/status filter tabs (e.g. Upcoming / Past) and which tab is active."""
    try:
        info = page.evaluate("""() => {
            const tabKeywords = new Set(['upcoming', 'past', 'all events', 'future', 'archive']);
            const candidates = Array.from(
                document.querySelectorAll('[role="tab"], [role="tablist"] button, [role="tablist"] a, button, a')
            );
            const tabs = [];
            let activeTab = null;
            for (const el of candidates) {
                const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                if (!txt || txt.length > 24) continue;
                if (!tabKeywords.has(txt.toLowerCase())) continue;
                const rect = el.getBoundingClientRect();
                if (rect.width <= 0 || rect.height <= 0) continue;
                const isSelected = el.getAttribute('aria-selected') === 'true'
                    || el.getAttribute('data-state') === 'active'
                    || /\\bactive\\b|\\bselected\\b/i.test(el.className || '');
                if (!tabs.includes(txt)) tabs.push(txt);
                if (isSelected && !activeTab) activeTab = txt;
            }
            return { available_tabs: tabs, active_tab: activeTab };
        }""")
        return info if isinstance(info, dict) else {"available_tabs": [], "active_tab": None}
    except Exception:
        return {"available_tabs": [], "active_tab": None}


def _click_tab_by_label(page: Any, label: str) -> bool:
    """Clicks a visible filter tab matching `label` (case-insensitive)."""
    try:
        clicked = page.evaluate("""(targetLabel) => {
            const needle = (targetLabel || '').trim().toLowerCase();
            const candidates = Array.from(
                document.querySelectorAll('[role="tab"], [role="tablist"] button, [role="tablist"] a, button, a')
            );
            for (const el of candidates) {
                const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                if (txt.toLowerCase() !== needle) continue;
                const rect = el.getBoundingClientRect();
                if (rect.width > 0 && rect.height > 0 && !el.disabled) {
                    el.scrollIntoView({ behavior: 'instant', block: 'center' });
                    el.click();
                    return true;
                }
            }
            return false;
        }""", label)
        return bool(clicked)
    except Exception:
        return False


def _render_with_browser(
    browser: Any,
    url: str,
    include_past_tabs: bool = False,
) -> Tuple[bool, str]:
    """Renders a single URL inside an existing Playwright browser with scroll/API capture."""
    try:
        safe_url = validate_url(url)
    except UnsafeURLError as exc:
        return False, f"Blocked URL: {exc}"

    context = browser.new_context(
        user_agent=USER_AGENT,
        locale="en-GB",
        timezone_id="Asia/Calcutta",
        viewport={"width": 1280, "height": 800},
    )
    try:
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        def _route_handler(route: Any) -> None:
            req_url = route.request.url
            if req_url.startswith(("http://", "https://")):
                try:
                    validate_url(req_url, resolve_dns=False)
                except UnsafeURLError:
                    route.abort()
                    return
            route.continue_()

        page.route("**/*", _route_handler)

        captured_api_payloads: List[Dict[str, Any]] = []
        seen_api_signatures: set[str] = set()
        api_counter = {"count": 0}
        pagination_state: Dict[str, Any] = {"has_more": None, "has_next_cursor": False}

        def handle_response(response: Any) -> None:
            try:
                resp_url = response.url
                resp_lower = resp_url.lower()
                if any(skip in resp_lower for skip in _IGNORED_API_URL_SUBSTRINGS):
                    return
                content_type = response.headers.get("content-type", "").lower()
                if "json" not in content_type and response.request.resource_type not in ("xhr", "fetch"):
                    return
                if response.status >= 400:
                    return
                body_text = response.text()
                if not body_text or len(body_text) < 20:
                    return
                parsed = json.loads(body_text)
                if not _is_relevant_api_payload(parsed):
                    return
                has_more, has_cursor = _extract_pagination_info(parsed)
                if has_more is not None:
                    pagination_state["has_more"] = has_more
                    pagination_state["has_next_cursor"] = has_cursor
                sig = f"{resp_url}::{len(body_text)}"
                if sig not in seen_api_signatures:
                    seen_api_signatures.add(sig)
                    captured_api_payloads.append({"url": resp_url, "data": parsed})
                    api_counter["count"] += 1
            except Exception:
                pass

        page.on("response", handle_response)

        timeout_ms = LISTING_TIMEOUT_SECONDS * 1000
        try:
            page.goto(safe_url, wait_until="domcontentloaded", timeout=timeout_ms)
        except Exception:
            page.goto(safe_url, wait_until="commit", timeout=timeout_ms)

        # Wait briefly for initial hydration / cards rather than fixed long sleep
        try:
            page.wait_for_selector(
                ".timeline-section, [class*='event-card'], [class*='content-card'], main a[href]",
                timeout=3000,
            )
        except Exception:
            page.wait_for_timeout(1200)

        page.evaluate("""() => {
            window.__preservedSectionsByDate = new Map();
            window.__seenCardKeys = new Set();
            window.__snapshotTimeline = () => {
                const docEl = document.body || document.documentElement;
                const scrollHeight = docEl ? docEl.scrollHeight : 0;
                const sections = document.querySelectorAll('.timeline-section');
                let newCount = 0;
                sections.forEach(sec => {
                    const dateTag = sec.querySelector('[class*="date-title"], [class*="timeline-title"]');
                    const dateKey = dateTag ? dateTag.innerText.trim() : '__default__';

                    if (!window.__preservedSectionsByDate.has(dateKey)) {
                        const wrapper = document.createElement('div');
                        wrapper.className = 'timeline-section preserved-section';
                        if (dateTag) {
                            wrapper.appendChild(dateTag.cloneNode(true));
                        }
                        window.__preservedSectionsByDate.set(dateKey, wrapper);
                    }
                    const targetSec = window.__preservedSectionsByDate.get(dateKey);

                    let cards = Array.from(sec.querySelectorAll('[class*="card-wrapper"], [class*="content-card"], [class*="event-card"]'));
                    if (cards.length === 0) {
                        cards = Array.from(sec.querySelectorAll('a[href]')).filter(a => {
                            const href = a.getAttribute('href') || '';
                            return a.getAttribute('aria-label') && !href.includes('k=c');
                        });
                    }

                    cards.forEach(card => {
                        const linkEl = card.tagName === 'A' ? card : card.querySelector('a[href]');
                        const href = linkEl ? (linkEl.getAttribute('href') || '') : '';
                        if (href.includes('k=c')) return;
                        const cardKey = href || card.innerText.slice(0, 80);
                        if (cardKey && !window.__seenCardKeys.has(cardKey)) {
                            window.__seenCardKeys.add(cardKey);
                            targetSec.appendChild(card.cloneNode(true));
                            newCount++;
                        }
                    });
                });
                return {
                    newCount,
                    totalCards: window.__seenCardKeys.size,
                    totalLinks: document.querySelectorAll('a[href]').length,
                    scrollHeight,
                    atBottom: scrollHeight <= 0 || (window.innerHeight + window.scrollY) >= (scrollHeight - 150)
                };
            };
        }""")

        scroll_stats = {"scrolls_performed": 0, "load_more_clicks": 0}

        def _scroll_until_exhausted(scroll_limit: int, phase_label: str) -> Dict[str, Any]:
            prev_state = page.evaluate("window.__snapshotTimeline()")
            prev_api_count = api_counter["count"]
            stale_rounds = 0
            click_only_rounds = 0

            for scroll_idx in range(scroll_limit):
                scroll_stats["scrolls_performed"] += 1
                clicked_more = _click_load_more_if_present(page)
                if clicked_more:
                    scroll_stats["load_more_clicks"] += 1
                    try:
                        page.wait_for_load_state("networkidle", timeout=1500)
                    except Exception:
                        pass

                page.evaluate("""() => {
                    const docEl = document.body || document.documentElement;
                    if (!docEl) return;
                    const nextY = window.scrollY + 1600;
                    const maxY = docEl.scrollHeight;
                    window.scrollTo(0, Math.min(nextY, maxY));
                }""")
                wait_ms = 1100 if (clicked_more or pagination_state["has_more"]) else 550
                page.wait_for_timeout(wait_ms)

                if api_counter["count"] > prev_api_count:
                    page.wait_for_timeout(500)

                state = page.evaluate("window.__snapshotTimeline()")
                cur_api_count = api_counter["count"]

                content_progressed = (
                    state["newCount"] > 0
                    or state["totalCards"] > prev_state["totalCards"]
                    or state["totalLinks"] > prev_state["totalLinks"]
                    or state["scrollHeight"] > prev_state["scrollHeight"]
                    or cur_api_count > prev_api_count
                )

                if content_progressed:
                    stale_rounds = 0
                    click_only_rounds = 0
                elif clicked_more and click_only_rounds < 2:
                    click_only_rounds += 1
                else:
                    stale_rounds += 1
                    # Nudge IntersectionObserver near bottom if API still reports more items.
                    if state["atBottom"] and pagination_state["has_more"] and stale_rounds == 1:
                        page.evaluate("""() => {
                            const docEl = document.body || document.documentElement;
                            if (!docEl) return;
                            window.scrollBy(0, -350);
                            window.scrollTo(0, docEl.scrollHeight);
                        }""")
                        page.wait_for_timeout(900)
                    bottom_limit = 4 if pagination_state["has_more"] else 2
                    if state["atBottom"] and stale_rounds >= bottom_limit:
                        logger.info(
                            "Reached page bottom (%s) after %s scrolls (cards=%s, api_responses=%s, has_more=%s).",
                            phase_label,
                            scroll_idx + 1,
                            state["totalCards"],
                            cur_api_count,
                            pagination_state["has_more"],
                        )
                        break
                    if stale_rounds >= 5:
                        logger.info(
                            "Stopped scrolling (%s) after %s stale rounds (cards=%s, api_responses=%s, has_more=%s).",
                            phase_label,
                            stale_rounds,
                            state["totalCards"],
                            cur_api_count,
                            pagination_state["has_more"],
                        )
                        break

                prev_state = state
                prev_api_count = cur_api_count

            return page.evaluate("window.__snapshotTimeline()")

        effective_max_scrolls = max(MAX_SCROLLS, 30)
        final_state = _scroll_until_exhausted(effective_max_scrolls, "default_view")

        tab_info = _inspect_filter_tabs(page)
        available_tabs = tab_info.get("available_tabs") or []
        active_tab = tab_info.get("active_tab")
        checked_past_tab = False

        if include_past_tabs and any(t.lower() == "past" for t in available_tabs):
            if (active_tab or "").lower() != "past" and _click_tab_by_label(page, "Past"):
                checked_past_tab = True
                logger.info(f"Clicked 'Past' tab on {url} to inspect past calendar events.")
                page.wait_for_timeout(1200)
                try:
                    page.wait_for_load_state("networkidle", timeout=2000)
                except Exception:
                    pass
                page.evaluate("window.__snapshotTimeline()")
                final_state = _scroll_until_exhausted(min(effective_max_scrolls, 10), "past_tab")

        try:
            page.wait_for_load_state("networkidle", timeout=2000)
        except Exception:
            pass
        final_state = page.evaluate("window.__snapshotTimeline()")

        page.evaluate("""() => {
            const docEl = document.body || document.documentElement;
            if (docEl && window.__preservedSectionsByDate && window.__preservedSectionsByDate.size > 0 && window.__seenCardKeys.size > 0) {
                const container = document.createElement('div');
                container.id = 'preserved-timeline-sections';
                window.__preservedSectionsByDate.forEach(sec => container.appendChild(sec));
                docEl.insertBefore(container, docEl.firstChild);
            }
        }""")

        final_url = page.url or safe_url
        validate_url(final_url)
        fetch_metadata = {
            "url": url,
            "final_url": final_url,
            "api_payloads": len(captured_api_payloads),
            "dom_cards_preserved": final_state.get("totalCards", 0) if isinstance(final_state, dict) else 0,
            "scrolls_performed": scroll_stats["scrolls_performed"],
            "load_more_clicks": scroll_stats["load_more_clicks"],
            "pagination_has_more": pagination_state["has_more"],
            "available_tabs": available_tabs,
            "active_tab": active_tab,
            "checked_past_tab": checked_past_tab,
        }
        rendered_html = _inject_captured_api_data(
            page.content(),
            captured_api_payloads,
            fetch_metadata=fetch_metadata,
        )
        logger.info(
            "Rendered %s chars from %s via Playwright (api_payloads=%s, cards=%s, clicks=%s, tabs=%s, active_tab=%s, has_more=%s).",
            len(rendered_html),
            url,
            len(captured_api_payloads),
            fetch_metadata["dom_cards_preserved"],
            scroll_stats["load_more_clicks"],
            available_tabs,
            active_tab,
            pagination_state["has_more"],
        )
        return True, rendered_html
    except UnsafeURLError as exc:
        return False, f"Blocked redirect URL: {exc}"
    except Exception as exc:
        err_msg = f"Failed to fetch {url} with Playwright: {exc}"
        logger.error(err_msg)
        return False, err_msg
    finally:
        context.close()


def _fetch_playwright(url: str, include_past_tabs: bool = False) -> Tuple[bool, str]:
    """Single-URL Playwright Chromium fetch wrapper."""
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )
            try:
                return _render_with_browser(browser, url, include_past_tabs=include_past_tabs)
            finally:
                browser.close()
    except Exception as exc:
        return False, f"Failed to fetch {url} with Playwright: {exc}"


def fetch_page(url: str, include_past_tabs: bool = False) -> Tuple[bool, str]:
    """Fetches a single URL using httpx fast-path with SSRF checks, falling back to Playwright."""
    try:
        safe_url = validate_url(url)
    except UnsafeURLError as exc:
        return False, f"Blocked URL: {exc}"

    if any(k in safe_url.lower() for k in ("lu.ma", "luma.com")):
        return _fetch_playwright(safe_url, include_past_tabs=include_past_tabs)

    ok, html_or_err = _fetch_httpx(safe_url)
    if ok and not _needs_playwright(safe_url, html_or_err):
        logger.info(f"Fetched {len(html_or_err)} chars from {safe_url} via httpx fast-path")
        return True, html_or_err

    if not ok and html_or_err.startswith("Blocked URL:"):
        return False, html_or_err

    return _fetch_playwright(safe_url, include_past_tabs=include_past_tabs)


def fetch_pages_batch(urls: List[str], include_past_tabs: bool = False) -> Dict[str, Tuple[bool, str]]:
    """
    Fetches multiple listing URLs quickly:
    - Validates all URLs against SSRF rules first.
    - Runs static httpx fetches concurrently in a thread pool.
    - Shares ONE Playwright Chromium browser instance across any JS-heavy URLs.
    """
    results: Dict[str, Tuple[bool, str]] = {}
    httpx_candidates: List[str] = []
    playwright_queue: List[str] = []

    for url in urls:
        try:
            safe_url = validate_url(url)
        except UnsafeURLError as exc:
            results[url] = (False, f"Blocked URL: {exc}")
            continue

        if any(k in safe_url.lower() for k in ("lu.ma", "luma.com")):
            playwright_queue.append(url)
        else:
            httpx_candidates.append(url)

    if httpx_candidates:
        workers = min(len(httpx_candidates), 6)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {pool.submit(_fetch_httpx, u): u for u in httpx_candidates}
            for fut in as_completed(future_map):
                u = future_map[fut]
                try:
                    ok, content = fut.result()
                except Exception as exc:
                    results[u] = (False, str(exc))
                    continue

                if ok and not _needs_playwright(u, content):
                    logger.info(f"Fetched {len(content)} chars from {u} via httpx fast-path")
                    results[u] = (True, content)
                elif not ok and content.startswith("Blocked URL:"):
                    results[u] = (False, content)
                else:
                    playwright_queue.append(u)

    if playwright_queue:
        from playwright.sync_api import sync_playwright

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                try:
                    for u in playwright_queue:
                        logger.info(f"Rendering page with shared Playwright Chromium: {u}")
                        results[u] = _render_with_browser(
                            browser,
                            u,
                            include_past_tabs=include_past_tabs,
                        )
                finally:
                    browser.close()
        except Exception as exc:
            for u in playwright_queue:
                if u not in results:
                    results[u] = (False, f"Failed to fetch {u} with Playwright: {exc}")

    return results
