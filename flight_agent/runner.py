from __future__ import annotations

from dotenv import load_dotenv

from .notifications import send_email
from .serpapi_client import search_roundtrip
from .sheets import export_to_google_sheets
from .storage import load_settings, save_results_csv


def run_once(send_notification: bool = True, export_sheets: bool = True):
    load_dotenv(dotenv_path=".env.example")
    settings = load_settings()
    rows = search_roundtrip(settings)
    max_r = int(settings.get("max_results", 10))
    save_results_csv(rows[:max_r])

    sheet_status = "Google Sheets export skipped."
    if export_sheets:
        try:
            sheet_status = export_to_google_sheets(rows, settings.get("google_sheet_name", "Flight Price Tracker"))
        except Exception as exc:
            sheet_status = f"Google Sheets export failed: {exc}"

    email_status = "Email notification skipped."
    if send_notification:
        try:
            send_email(rows, settings.get("price_alert_threshold"))
            email_status = "Email notification sent."
        except Exception as exc:
            email_status = f"Email notification failed: {exc}"

    return rows, sheet_status, email_status
