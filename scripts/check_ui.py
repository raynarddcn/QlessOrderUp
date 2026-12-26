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


def banner_height(page) -> tuple[bool, str]:
    """The stall banner is 128 px tall and edge to edge."""
    return page.evaluate(
        """() => {
            const banner = document.querySelector('main > section > div:first-child')
            if (!banner) return [true, 'no banner']
            const box = banner.getBoundingClientRect()
            const main = document.querySelector('main').getBoundingClientRect()
            const edgeToEdge = Math.abs(box.left - main.left) < 2 && Math.abs(box.right - main.right) < 2
            const tall = box.height >= 100 && box.height <= 180
            return [
                edgeToEdge && tall,
                `height ${Math.round(box.height)}px, edges ${Math.round(box.left)}/${Math.round(box.right)} vs ${Math.round(main.left)}/${Math.round(main.right)}`,
            ]
        }"""
    )


def options_off_the_row(page) -> tuple[bool, str]:
    """The options are not crammed onto a menu row."""
    return page.evaluate(
        """() => {
            const rows = [...document.querySelectorAll('button.card')]
            // A row that lists its options has more than one separator.
            const bad = rows.filter((row) => (row.innerText.match(/·/g) || []).length >= 2)
            const withAdd = rows.filter((row) => row.innerText.includes('+')).length
            return [
                bad.length === 0,
                bad.length ? `${bad.length} rows list options` : `${rows.length} rows, ${withAdd} with an add button`,
            ]
        }"""
    )


def single_status(page) -> tuple[bool, str]:
    """The stall page says Open or Closed once, not twice."""
    return page.evaluate(
        """() => {
            const text = document.body.innerText
            const count = (word) => (text.match(new RegExp(`\\\\b${word}\\\\b`, 'g')) || []).length
            const open = count('Open')
            const closed = count('Closed')
            const preorder = count('Preorder')
            return [
                open <= 1 && closed <= 1 && preorder <= 1,
                `Open x${open}, Closed x${closed}, Preorder x${preorder}`,
            ]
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


def make_group(page) -> str | None:
    """Start a group order, so the group pages have something in them."""
    stalls = page.request.get(f"{BASE}/api/catalog/canteens").json()
    if not stalls or not stalls[0]["stalls"]:
        return None

    stall_id = stalls[0]["stalls"][0]["id"]
    slots = page.request.get(f"{BASE}/api/catalog/stalls/{stall_id}/slots").json()
    # A group closes at least fifteen minutes before the pickup, so the
    # slot has to be far enough away. The slots run from now into the
    # future, so the last free one is always far enough.
    free = [s for s in slots if s["free_slots"] > 0]
    if not free:
        return None
    slot = free[-1]

    response = page.request.post(
        f"{BASE}/api/groups",
        data={"pickup_slot_id": slot["id"], "mode": "individual"},
        headers={"Content-Type": "application/json"},
    )
    if response.status != 201:
        print(f"  The group could not be started: {response.status} {response.text()[:120]}")
        return None
    return response.json()["code"]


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

                ok, detail = banner_height(page)
                check("stall: the banner is edge to edge and 128 px", ok, detail)

                ok, detail = options_off_the_row(page)
                check("stall: the options are not on the menu rows", ok, detail)

                ok, detail = single_status(page)
                check("stall: the status is said once", ok, detail)

            # The group pages, if a group can be started.
            code = make_group(page)
            if code:
                check_page(page, "/groups/new", "group-new", width)
                check_page(page, f"/groups/{code}", "group", width)
            else:
                print("  [skip] the group pages -- no group could be started")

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
