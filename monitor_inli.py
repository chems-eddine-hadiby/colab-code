#!/usr/bin/env python3
"""Watch In'li Paris rental listings and email structured details for new ads."""
import json
import os
import re
import sys
from html import escape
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


class TextParser(HTMLParser):
    """Extract readable text from a detail page without needing a browser."""
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        text = " ".join(data.split())
        if text:
            self.parts.append(text)


def get_page(url):
    request = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; InliListingWatcher/1.0; +https://github.com)"
    })
    with urlopen(request, timeout=40) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_listings():
    html = get_page(PAGE_URL)
    parser = ListingParser()
    parser.feed(html)
    if not parser.items:
        raise RuntimeError(
            "No listing links found. In'li may have changed its page markup; "
            "existing history was left untouched."
        )
    return parser.items


def first_match(pattern, text, flags=re.IGNORECASE):
    match = re.search(pattern, text, flags)
    return match.group(1).strip() if match else None


def extract_listing_details(url, card_text):
    """Parse structured fields from the listing card and, when possible, its detail page."""
    details = {
        "type": first_match(r"((?:Studio|T\\s?\\d+|\\d+\\s+pièces?))", card_text),
        "surface": first_match(r"(\\d+(?:[,.]\\d+)?)\\s*m²", card_text),
        "arrondissement": first_match(r"(Paris\\s+\\d{1,2}(?:er|ème|e))", card_text),
        "rent_cc": first_match(r"(\\d[\\d\\s.,]*)\\s*€\\s*cc", card_text),
        "rent_excluding_charges": None,
        "charges": None,
        "bedrooms": None,
        "floor": None,
        "reference": None,
        "features": [],
        "description": None,
    }

    try:
        page_html = get_page(url)
        parser = TextParser()
        parser.feed(page_html)
        text = " ".join(parser.parts)

        details["rent_cc"] = first_match(r"(\\d[\\d\\s.,]*)\\s*€\\s*cc\\s*/\\s*mois", text) or details["rent_cc"]
        details["rent_excluding_charges"] = first_match(r"Loyer hors charges\\s+(\\d[\\d\\s.,]*)\\s*€", text)
        details["charges"] = first_match(r"Provisions de charges\\s+(\\d[\\d\\s.,]*)\\s*€", text)
        details["bedrooms"] = first_match(r"(\\d+)\\s+chambre", text)
        details["floor"] = first_match(r"(\\d+(?:er|ème|e)?\\s+étage)", text)
        details["reference"] = first_match(r"Référence logement:\\s*([A-Z0-9 -]+)", text)
        if re.search(r"Parking", text, re.IGNORECASE):
            details["features"].append("Parking")
        if re.search(r"Ascenseur", text, re.IGNORECASE):
            details["features"].append("Ascenseur")
        if re.search(r"Meublé", text, re.IGNORECASE):
            details["features"].append("Meublé")
        description = first_match(r"À propos de ce bien\\s+(.*?)(?:Diagnostic de performance|Le quartier)", text)
        if description:
            details["description"] = description[:650]
    except Exception as exc:
        print(f"Could not fetch detail page {url}: {exc}", file=sys.stderr)

    return details


def display(value, suffix=""):
    return f"{value}{suffix}" if value else "Not specified by In'li"


def send_email(to_address, subject, body, html_body):
    api_key = os.getenv("RESEND_API_KEY")
    sender = os.getenv("EMAIL_FROM") or "onboarding@resend.dev"

    if not api_key:
        raise RuntimeError("RESEND_API_KEY is missing; refusing to save history without sending the alert.")

    payload = {
        "from": f"In'li Paris Alerts <{sender}>",
        "to": to_address,
        "subject": subject,
        "text": body,
        "html": html_body,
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


def format_listing(url, title):
    d = extract_listing_details(url, title)
    rows = [
        ("Apartment", display(d["type"])),
        ("Monthly rent (charges included)", display(d["rent_cc"], " €")),
        ("Rent excluding charges", display(d["rent_excluding_charges"], " €")),
        ("Monthly charges", display(d["charges"], " €")),
        ("Arrondissement", display(d["arrondissement"])),
        ("Surface area", display(d["surface"], " m²")),
        ("Bedrooms", display(d["bedrooms"])),
        ("Floor", display(d["floor"])),
        ("Reference", display(d["reference"])),
        ("Features", ", ".join(d["features"]) if d["features"] else "Not specified"),
    ]
    text_lines = [f"NEW APARTMENT — {d['type'] or 'Apartment'}", ""]
    text_lines.extend(f"{label}: {value}" for label, value in rows)
    if d["description"]:
        text_lines.extend(["", "Description:", d["description"]])
    text_lines.extend(["", f"View listing: {url}"])
    html_rows = "".join(
        f"<tr><th style='text-align:left;padding:7px;border-bottom:1px solid #eee'>{escape(label)}</th>"
        f"<td style='padding:7px;border-bottom:1px solid #eee'>{escape(str(value))}</td></tr>"
        for label, value in rows
    )
    description_html = (
        f"<p>{escape(d['description'])}</p>" if d["description"] else ""
    )
    html = (
        "<div style='font-family:Arial,sans-serif;max-width:620px'>"
        f"<h2>New apartment in {escape(d['arrondissement'] or 'Paris')}</h2>"
        f"<p style='font-size:20px;font-weight:bold'>{escape(d['rent_cc'] or 'Rent not specified')} "
        "€ / month (charges included)</p>"
        f"<table style='border-collapse:collapse;width:100%'>{html_rows}</table>"
        f"{description_html}<p><a href='{escape(url, quote=True)}'>Open the In'li listing</a></p>"
        "</div>"
    )
    return "\\n".join(text_lines), html, d


def main():
    current = fetch_listings()
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)

    if STATE_FILE.exists():
        previous = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        known_urls = set(previous.get("urls", []))
        new_items = {url: title for url, title in current.items() if url not in known_urls}
        if new_items:
            text_blocks = []
            html_blocks = []
            for url, title in sorted(new_items.items()):
                body, html, details = format_listing(url, title)
                text_blocks.append(body)
                html_blocks.append(html)
                print(f"New listing: {title} | {url} | {details}")
            body = (
                f"{len(new_items)} new apartment(s) found on In'li Paris.\\n\\n"
                + "\\n\\n------------------------------\\n\\n".join(text_blocks)
                + f"\\n\\nPage monitored: {PAGE_URL}"
            )
            html_body = (
                f"<h1>{len(new_items)} new apartment(s) on In'li Paris</h1>"
                + "".join(html_blocks)
                + f"<hr><p><a href='{escape(PAGE_URL, quote=True)}'>Monitored In'li page</a></p>"
            )
            send_email(
                ALERT_EMAIL,
                f"In'li Paris: {len(new_items)} new apartment(s)",
                body,
                html_body,
            )
            print(f"Processed {len(new_items)} new listing(s).")
        else:
            print(f"No new listings. Currently tracking {len(current)}.")
    else:
        print(f"Initial baseline saved: {len(current)} existing listing(s); no email sent.")

    STATE_FILE.write_text(
        json.dumps({"urls": sorted(current)}, ensure_ascii=False, indent=2) + "\\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
