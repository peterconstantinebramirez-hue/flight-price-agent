from __future__ import annotations

import os
from typing import Any, Dict, List

import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def export_to_google_sheets(rows: List[Dict[str, Any]], sheet_name: str) -> str:
    if not rows:
        return "No rows to export."
    credentials_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials.json")
    creds = Credentials.from_service_account_file(credentials_file, scopes=SCOPES)
    client = gspread.authorize(creds)
    spreadsheet = client.open(sheet_name)
    worksheet = spreadsheet.sheet1

    headers = list(rows[0].keys())
    existing = worksheet.get_all_values()
    if not existing:
        worksheet.append_row(headers)
    worksheet.append_rows([[row.get(h, "") for h in headers] for row in rows], value_input_option="USER_ENTERED")
    return f"Exported {len(rows)} rows to Google Sheet: {sheet_name}"
