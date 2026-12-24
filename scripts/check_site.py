#!/usr/bin/env python3
"""Lightweight HTML and link check for the static site. Uses only the standard library."""

from __future__ import annotations

import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
REQUIRED_FILES = ("index.html", "styles.css", "favicon.svg", "og.png", "CNAME")
USER_AGENT = "daniissac.com-site-check/1.0 (+https://daniissac.com/)"
TIMEOUT_SECONDS = 20
RETRIES = 2
# LinkedIn returns 999 to automated clients even when the public profile exists.
BOT_BLOCKED_HOSTS = {"www.linkedin.com", "linkedin.com"}
BOT_BLOCKED_STATUSES = {403, 999}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.refs: list[tuple[str, str]] = []
        self.lang = ""
        self.has_title = False
        self.has_main = False
        self._in_title = False
        self.title_text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if tag == "html":
            self.lang = attributes.get("lang", "")
        if tag == "title":
            self._in_title = True
            self.has_title = True
        if tag == "main" and attributes.get("id") == "main":
            self.has_main = True
        element_id = attributes.get("id")
        if element_id:
            self.ids.add(element_id)
        for attr in ("href", "src"):
            if attr in attributes:
                self.refs.append((attr, attributes[attr]))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_text += data


def local_path_for(url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme or parsed.netloc:
        return None
    path = unquote(parsed.path)
    if not path or path == "/":
        return ROOT / "index.html"
    if path.startswith("/"):
        return ROOT / path.lstrip("/")
    return ROOT / path


def check_external(url: str) -> str | None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        method="GET",
    )
    last_error = "request failed"
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                status = response.getcode()
                if 200 <= status < 400:
                    return None
                last_error = f"HTTP {status}"
        except urllib.error.HTTPError as error:
            host = urlparse(url).hostname or ""
            if host in BOT_BLOCKED_HOSTS and error.code in BOT_BLOCKED_STATUSES:
                return None
            last_error = f"HTTP {error.code}"
        except urllib.error.URLError as error:
            last_error = str(error.reason)
        if attempt < RETRIES:
            time.sleep(1.5 * (attempt + 1))
    return last_error


def main() -> int:
    errors: list[str] = []

    for name in REQUIRED_FILES:
        if not (ROOT / name).is_file():
            errors.append(f"missing required file: {name}")

    if not INDEX.is_file():
        print("\n".join(errors) or "index.html is missing", file=sys.stderr)
        return 1

    parser = PageParser()
    parser.feed(INDEX.read_text(encoding="utf-8"))
    parser.close()

    if parser.lang != "en":
        errors.append('html element must set lang="en"')
    if not parser.has_title or not parser.title_text.strip():
        errors.append("document title is missing")
    if not parser.has_main:
        errors.append('main landmark with id="main" is missing')
    if "main" not in parser.ids:
        errors.append("skip-link target #main is missing")

    seen_external: set[str] = set()
    for attr, raw in parser.refs:
        value = raw.strip()
        if not value or value.startswith(("mailto:", "tel:", "javascript:")):
            continue
        if value.startswith("#"):
            target = value[1:]
            if target not in parser.ids:
                errors.append(f"broken fragment {attr}={value}")
            continue

        local = local_path_for(value)
        if local is not None:
            if not local.is_file():
                errors.append(f"missing local {attr}={value}")
            continue

        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"}:
            errors.append(f"unsupported {attr}={value}")
            continue
        if value in seen_external:
            continue
        seen_external.add(value)
        failure = check_external(value)
        if failure:
            errors.append(f"broken external {attr}={value} ({failure})")
        else:
            print(f"ok  {value}")

    if errors:
        print("Site check failed:", file=sys.stderr)
        for error in errors:
            print(f"  {error}", file=sys.stderr)
        return 1

    print(f"Checked {len(parser.refs)} references in index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
