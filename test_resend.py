#!/usr/bin/env python3
"""Send a clearly labelled sample email to verify Resend configuration."""
import os
import sys
from html import escape

import requests

API_URL = "https://api.resend.com/emails"
RECIPIENT = os.getenv("ALERT_EMAIL", "chemsseddine.hadiby@gmail.com")
SENDER = os.getenv("EMAIL_FROM") or "onboarding@resend.dev"


def main():
    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        raise RuntimeError(
            "RESEND_API_KEY is missing. Add it under Settings > Secrets and variables > Actions."
        )

    # These are deliberately fictional demo values, not a real In'li listing.
    demo = {
        "type": "T2",
        "rent": "1 250",
        "district": "Paris 11e",
        "surface": "42",
        "bedrooms": "1",
        "floor": "3e étage",
        "reference": "DEMO-2026",
    }
    subject = "TEST — In'li Paris Alerts / Resend delivery check"
    text_body = (
        "This is a TEST email. It confirms that the In'li monitor can reach Resend.\n\n"
        "The apartment details below are fictional sample data, not a real listing.\n"
        f"Apartment: {demo['type']}\n"
        f"Rent (charges included): {demo['rent']} € / month\n"
        f"Arrondissement: {demo['district']}\n"
        f"Surface area: {demo['surface']} m²\n"
        f"Bedrooms: {demo['bedrooms']}\n"
        f"Floor: {demo['floor']}\n"
        f"Reference: {demo['reference']}\n\n"
        "No In'li listing was checked and no listing history was changed."
    )
    fields = [
        ("Apartment", demo["type"]),
        ("Monthly rent (charges included)", f"{demo['rent']} €"),
        ("Arrondissement", demo["district"]),
        ("Surface area", f"{demo['surface']} m²"),
        ("Bedrooms", demo["bedrooms"]),
        ("Floor", demo["floor"]),
        ("Reference", demo["reference"]),
    ]
    rows = "".join(
        f"<tr><th style='text-align:left;padding:8px;border-bottom:1px solid #eee'>{escape(k)}</th>"
        f"<td style='padding:8px;border-bottom:1px solid #eee'>{escape(v)}</td></tr>"
        for k, v in fields
    )
    html_body = (
        "<div style='font-family:Arial,sans-serif;max-width:620px'>"
        "<div style='padding:12px;background:#fff3cd;border:1px solid #ffe69c'>"
        "<strong>TEST EMAIL — NOT A REAL APARTMENT LISTING</strong></div>"
        "<h2>Resend delivery test successful</h2>"
        "<p>This sample previews the structured layout used by In'li alerts.</p>"
        f"<table style='border-collapse:collapse;width:100%'>{rows}</table>"
        "<p>No In'li listing was checked and no listing history was changed.</p>"
        "</div>"
    )
    payload = {
        "from": f"In'li Paris Alerts <{SENDER}>",
        "to": [RECIPIENT],
        "subject": subject,
        "text": text_body,
        "html": html_body,
    }
    response = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=30,
    )
    if response.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Resend rejected the test email (HTTP {response.status_code}): {response.text}"
        )
    result = response.json()
    print(f"Resend accepted the test email for {RECIPIENT}.")
    print(f"Resend email ID: {result.get('id', 'not returned')}")
    print("Check your inbox and spam folder. This test did not touch listing history.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
