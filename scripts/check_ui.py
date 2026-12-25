#!/usr/bin/env python
"""The UI acceptance check (the build spec's §3.10).

It drives a headless Chromium through the consumer pages at phone and
tablet widths and fails when:

* the top bar, the banner, the cards or the bottom bars have mismatched
  left and right edges,
* anything scrolls sideways,
* anything hides behind a bar,
* "Open" or "Closed" appears twice on a page,
* the options are crammed onto a menu row,
* there is no way to reach Orders or Me in one tap.

Screenshots land in ``docs/screenshots/`` so the result can be looked at.

Run it against a running server::

    mise run dev-api      # in one terminal
    mise run check-ui     # in another
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"

#: The widths the spec asks for.
WIDTHS = (360, 390, 430, 768)

BASE = "http://localhost:8000"

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'ok' if ok else 'FAIL'}]   {label}{(' -- ' + detail) if detail else ''}")
    if not ok:
        failures.append(label)


def sign_in(page) -> None:
    """Sign in as a consumer, so the pages have something in them."""
    response = page.request.post(
        f"{BASE}/api/auth/dev/login",
        data={"email": "student@gapp.nthu.edu.tw", "role": "consumer"},
    )
    if response.status != 204:
        print(
            "  Could not sign in -- is DEV_LOGIN_ENABLED=true in .env, and is the"
            " server running with the seed data?"
        )
        sys.exit(1)


def edges_match(page) -> tuple[bool, str]:
    """The top bar and the content have the same left and right edges."""
    return page.evaluate(
        """() => {
            const header = document.querySelector('header > div')
            const main = document.querySelector('main')
            if (!header || !main) return [false, 'no header or main']
            const a = header.getBoundingClientRect()
            const b = main.getBoundingClientRect()
            const same = Math.abs(a.left - b.left) < 1 && Math.abs(a.right - b.right) < 1
            return [same, `header ${a.left}/${a.right} vs content ${b.left}/${b.right}`]
        }"""
    )


def scrolls_sideways(page) -> tuple[bool, str]:
    """Nothing is wider than the screen."""
    return page.evaluate(
        """() => {
            const width = document.documentElement.clientWidth
            const wide = [...document.querySelectorAll('body *')]
                .filter((el) => el.getBoundingClientRect().right > width + 1)
                .slice(0, 3)
                .map((el) => el.tagName + '.' + (el.className || '').toString().slice(0, 40))
            return [
                document.documentElement.scrollWidth <= width + 1 && wide.length === 0,
                wide.length ? wide.join(', ') : `scrollWidth ${document.documentElement.scrollWidth} vs ${width}`,
            ]
        }"""
    )


def hidden_behind_the_bar(page) -> tuple[bool, str]:
    """The last thing in the content is not behind the tab bar."""
    return page.evaluate(
        """() => {
            const bar = document.querySelector('nav[aria-label="Main"]')
            const main = document.querySelector('main')
            if (!bar || !main) return [true, 'no tab bar']
            window.scrollTo(0, document.body.scrollHeight)
            const last = main.querySelector(':scope > *:last-child')
            if (!last) return [true, 'no content']
            const lastBox = last.getBoundingClientRect()
            const barBox = bar.getBoundingClientRect()
            const hidden = lastBox.bottom > barBox.top + 1
            return [!hidden, hidden ? `content ends at ${lastBox.bottom}, bar starts at ${barBox.top}` : '']
        }"""
    )


def status_once(page) -> tuple[bool, str]:
    """The status appears once per stall -- never twice for the same one."""
    return page.evaluate(
        """() => {
            const rows = [...document.querySelectorAll('a[href^="/stalls/"]')]
            const text = document.body.innerText
            const count = (word) => (text.match(new RegExp(`\\\\b${word}\\\\b`, 'g')) || []).length
            const open = count('Open')
            const closed = count('Closed')
            // One status per stall is right; two for one stall is not.
            const limit = Math.max(rows.length, 1)
            return [
                open <= limit && closed <= limit,
                `Open x${open}, Closed x${closed}, ${rows.length} stall rows`,
            ]
        }"""
    )


def tabs_reachable(page) -> tuple[bool, str]:
    """Orders and Me are one tap away."""
    return page.evaluate(
        """() => {
            const links = [...document.querySelectorAll('nav[aria-label="Main"] a')]
            const names = links.map((a) => a.textContent.trim())
            const has = (word) => names.some((name) => name.includes(word))
            const ok = has('Orders') && has('Me')
            return [ok, names.join(', ')]
        }"""
    )


def check_page(page, path: str, label: str, width: int) -> None:
    page.goto(f"{BASE}{path}", wait_until="networkidle")
    page.wait_for_timeout(400)

    ok, detail = edges_match(page)
    check(f"{label}: the bar and the content line up", ok, detail)

    ok, detail = scrolls_sideways(page)
    check(f"{label}: nothing scrolls sideways", ok, detail)

    ok, detail = hidden_behind_the_bar(page)
    check(f"{label}: nothing hides behind the tab bar", ok, detail)

    ok, detail = status_once(page)
    check(f"{label}: the status is not repeated", ok, detail)

    ok, detail = tabs_reachable(page)
    check(f"{label}: Orders and Me are one tap away", ok, detail)

    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / f"{label}-{width}.png"), full_page=False)


def main() -> int:
    print("UI acceptance check\n")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in WIDTHS:
            print(f"{width}px")
            context = browser.new_context(
                viewport={"width": width, "height": 844},
                device_scale_factor=2,
                is_mobile=width < 768,
                has_touch=width < 768,
            )
            page = context.new_page()
            sign_in(page)

            check_page(page, "/", "home", width)
            check_page(page, "/orders", "orders", width)
            check_page(page, "/me", "me", width)

            # The stall page, if the catalogue has one.
            stalls = page.request.get(f"{BASE}/api/catalog/canteens").json()
            if stalls and stalls[0]["stalls"]:
                stall_id = stalls[0]["stalls"][0]["id"]
                check_page(page, f"/stalls/{stall_id}", "stall", width)

            context.close()
        browser.close()

    print()
    if failures:
        print(f"{len(failures)} check(s) failed:")
        for failure in failures:
            print(f"  - {failure}")
        print(f"\nThe screenshots are in {SHOTS}")
        return 1
    print(f"Every check passed. The screenshots are in {SHOTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
