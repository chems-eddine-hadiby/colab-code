#!/usr/bin/env python3
"""Watch In'li Paris rental listings and email only newly discovered listings."""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from html.parser import HTMLParser

import requests

PAGE_URL = "https://www.inli.fr/locations/offres/paris-departement_d:75"
ALERT_EMAIL = os.getenv("ALERT_EMAIL", "chemsseddine.hadiby@gmail.com")
STATE_FILE = Path("data/inli_seen.json")
DETAIL_PATH = re.compile(r"/location-[^/]+/[A-Za-z0-9-]+/?$")


class ListingParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = {}
        self.current_href = None
        self.current_text = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            if DETAIL_PATH.search(urlparse(href).path):
                self.current_href = urljoin(PAGE_URL, href)
                self.current_text = []

    def handle_data(self, data):
        if self.current_href:
            text = " ".join(data.split())
            if text:
                self.current_text.append(text)

    def handle_endtag(self, tag):
        if tag == "a" and self.current_href:
            title = " ".join(self.current_text).strip()
            self.items[self.current_href] = title or self.current_href.rsplit("/", 1)[-1]
            self.current_href = None
            self.current_text = []


def fetch_listings():
    request = Request(PAGE_URL, headers={
        "User-Agent": "Mozilla/5.0 (compatible; InliListingWatcher/1.0; +https://github.com)"
    })
    with urlopen(request, timeout=40) as response:
        html = response.read().decode("utf-8", errors="replace")
    parser = ListingParser()
    parser.feed(html)
    if not parser.items:
        raise RuntimeError(
            "No listing links found. In'li may have changed its page markup; "
            "existing history was left untouched."
        )
    return parser.items


def send_email(to_address, subject, body):
    api_key = os.getenv("RESEND_API_KEY")
    sender = os.getenv("EMAIL_FROM") or "onboarding@resend.dev"

    if not api_key:
        raise RuntimeError("RESEND_API_KEY is missing; refusing to save history without sending the alert.")

    payload = {
        "from": f"In'li Paris Alerts <{sender}>",
        "to": to_address,
        "subject": subject,
        "text": body,
    }

    try:
        response = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=10,
        )
        if response.status_code not in [200, 201, 202]:
            raise RuntimeError(f"Resend API failed ({response.status_code}): {response.text}")
        print(f"Email sent successfully to {to_address}")
    except Exception as exc:
        print(f"Error sending email via Resend: {exc}", file=sys.stderr)
        raise


def main():
    current = fetch_listings()
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)

    if STATE_FILE.exists():
        previous = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        known_urls = set(previous.get("urls", []))
        new_items = {url: title for url, title in current.items() if url not in known_urls}
        if new_items:
            lines = [
                f"{len(new_items)} nouvelle(s) annonce(s) détectée(s) sur In'li Paris :",
                "",
            ]
            for url, title in sorted(new_items.items()):
                lines.extend([f"- {title}", f"  {url}", ""])
            lines.extend(["Page surveillée :", PAGE_URL])
            send_email(
                ALERT_EMAIL,
                f"In'li Paris : {len(new_items)} nouvelle(s) annonce(s)",
                "\n".join(lines),
            )
            print(f"Processed {len(new_items)} new listing(s).")
        else:
            print(f"No new listings. Currently tracking {len(current)}.")
    else:
        print(f"Initial baseline saved: {len(current)} existing listing(s); no email sent.")

    STATE_FILE.write_text(
        json.dumps({"urls": sorted(current)}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
