from __future__ import annotations

import os
import smtplib
from email.mime.text import MIMEText
from typing import Any, Dict, List


def format_email(rows: List[Dict[str, Any]], threshold: float | None = None) -> str:
    if not rows:
        return "No flight results were returned."
    cheapest = rows[0]
    lines = [
        "Flight price tracker update",
        "",
        f"Cheapest result: ${cheapest.get('price')} {cheapest.get('currency', 'USD')}",
        f"Route: {cheapest.get('origin')} → {cheapest.get('destination')}",
        f"Dates: {cheapest.get('departure_date')} to {cheapest.get('return_date')}",
        f"Flights: {cheapest.get('airline_route')}",
        f"Times: {cheapest.get('time_summary')}",
        f"Stops: {cheapest.get('stops')}",
        f"Google Flights link: {cheapest.get('source_url')}",
        "",
        "Accessibility reminder: request airline wheelchair assistance, preferably WCHC, directly with the airline after selecting an itinerary.",
        "",
        "Top results:",
    ]
    for idx, row in enumerate(rows[:5], 1):
        lines.append(f"{idx}. ${row.get('price')} - {row.get('airline_route')} - {row.get('time_summary')}")
    if threshold and cheapest.get("price") and float(cheapest["price"]) <= float(threshold):
        lines.insert(1, f"PRICE ALERT: fare is at or below ${threshold}.")
    return "\n".join(lines)


def send_email(rows: List[Dict[str, Any]], threshold: float | None = None) -> None:
    sender = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_APP_PASSWORD")
    recipient = os.getenv("EMAIL_TO", sender or "")
    if not sender or not password or not recipient:
        raise RuntimeError("Missing EMAIL_USER, EMAIL_APP_PASSWORD, or EMAIL_TO in .env")

    subject = "Flight price tracker update: IAD to Philippines"
    body = format_email(rows, threshold)
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, password)
        server.sendmail(sender, [recipient], msg.as_string())
