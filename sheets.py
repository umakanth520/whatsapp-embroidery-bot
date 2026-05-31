"""
sheets.py — Google Sheets logging via gspread (free, no cost)
Logs completed orders to Google Sheet with correct columns.
"""

import os
import json
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

# Column order must match your sheet header row exactly
COLUMNS = [
    "order_id",
    "customer_name",
    "customer_phone",
    "item",
    "fabric",
    "colour",
    "size",
    "budget",
    "deadline",
    "status"
]


def get_sheet():
    """Authenticate and return the Google Sheet worksheet."""
    creds_json = os.environ.get("SHEETS_CREDS")
    sheet_id   = os.environ.get("SHEET_ID")

    if not creds_json or not sheet_id:
        print("⚠️  SHEETS_CREDS or SHEET_ID not set. Skipping sheet log.")
        return None

    creds_dict = json.loads(creds_json)
    creds      = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    client     = gspread.authorize(creds)
    sheet      = client.open_by_key(sheet_id)
    return sheet.sheet1


def generate_order_id(sheet):
    """Generate next Order ID like ORD0001, ORD0002 etc."""
    try:
        records = sheet.get_all_values()
        # Count existing data rows (subtract 1 for header)
        count = max(len(records) - 1, 0)
        return f"ORD{str(count + 1).zfill(4)}"
    except Exception:
        return f"ORD{datetime.now().strftime('%H%M%S')}"


def ensure_header(sheet):
    """Add header row if sheet is empty."""
    try:
        first_row = sheet.row_values(1)
        if not first_row:
            sheet.append_row(COLUMNS)
            print("📝 Header row added to sheet.")
    except Exception as e:
        print(f"⚠️  Header check failed: {e}")


def log_order_to_sheet(order_data: dict):
    """
    Append one order row to Google Sheets.
    order_data keys should match COLUMNS (except order_id which is auto-generated).
    """
    try:
        sheet = get_sheet()
        if sheet is None:
            return

        ensure_header(sheet)
        order_id = generate_order_id(sheet)

        row = [
            order_id,
            order_data.get("customer_name",  ""),
            order_data.get("customer_phone", ""),
            order_data.get("item",           ""),
            order_data.get("fabric",         ""),
            order_data.get("colour",         ""),
            order_data.get("size",           ""),
            order_data.get("budget",         ""),
            order_data.get("deadline",       ""),
            order_data.get("status",         "Received"),
        ]

        sheet.append_row(row)
        print(f"✅ Order {order_id} logged to Google Sheets.")

    except Exception as e:
        print(f"❌ Sheets error: {e}")
        # Don't raise — bot should still work even if sheets fails
