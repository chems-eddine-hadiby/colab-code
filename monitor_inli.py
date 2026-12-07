#!/usr/bin/env python3
"""Watch In'li Paris rental listings and email only newly discovered listings."""
import json
import os
import re
import smtplib
import sys
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

PAGE_URL = "https://www.inli.fr/locations/offres/paris-departement_d:75"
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
            path = urlparse(href).path
            if DETAIL_PATH.search(path):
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


def send_email(new_items):
    username = os.environ["GMAIL_USERNAME"]
    app_password = os.environ["GMAIL_APP_PASSWORD"]
    recipient = os.environ.get("ALERT_EMAIL", username)

    message = EmailMessage()
    message["Subject"] = f"In'li Paris: {len(new_items)} nouvelle(s) annonce(s)"
    message["From"] = username
    message["To"] = recipient
    lines = [
        f"{len(new_items)} nouvelle(s) annonce(s) détectée(s) sur In'li Paris :",
        "",
    ]
    for url, title in sorted(new_items.items()):
        lines.extend([f"- {title}", f"  {url}", ""])
    lines.extend(["Page surveillée :", PAGE_URL])
    message.set_content("\n".join(lines))

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(username, app_password)
        smtp.send_message(message)


def main():
    current = fetch_listings()
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)

    if STATE_FILE.exists():
        previous = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        known_urls = set(previous.get("urls", []))
        new_items = {url: title for url, title in current.items() if url not in known_urls}
        if new_items:
            send_email(new_items)
            print(f"Sent email for {len(new_items)} new listing(s).")
        else:
            print(f"No new listings. Currently tracking {len(current)}.")
    else:
        # First successful run creates a baseline and deliberately sends no alert.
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
