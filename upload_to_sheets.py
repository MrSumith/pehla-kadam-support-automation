import os
from pathlib import Path
from google.oauth2 import service_account
from googleapiclient.discovery import build
from src.config import OUTPUT_DIR
from src.csv_utils import read_csv

def main():
    key_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials/service_account.json")
    spreadsheet_id = os.getenv("GOOGLE_SPREADSHEET_ID", "").strip()
    sheet_name = os.getenv("GOOGLE_SHEET_NAME", "Support Inbox")
    if not spreadsheet_id:
        raise RuntimeError("Set GOOGLE_SPREADSHEET_ID in .env")
    if not Path(key_file).exists():
        raise FileNotFoundError(f"Service-account JSON not found: {key_file}")
    rows = read_csv(OUTPUT_DIR / "reply_drafts.csv")
    headers = ["message_id", "intent", "draft_reply"]
    if len(rows) != 200 or list(rows[0].keys()) != headers:
        raise ValueError("Final CSV must have 200 rows and the required three columns")
    if sum(bool(r["draft_reply"].strip()) for r in rows) != 10:
        raise ValueError("Expected exactly 10 non-empty reply drafts")
    values = [headers] + [[r[h] for h in headers] for r in rows]
    credentials = service_account.Credentials.from_service_account_file(
        key_file, scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    service = build("sheets", "v4", credentials=credentials)
    escaped = sheet_name.replace("'", "''")
    target = f"'{escaped}'!A1:C"
    service.spreadsheets().values().clear(
        spreadsheetId=spreadsheet_id, range=target, body={}
    ).execute()
    result = service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id, range=f"'{escaped}'!A1:C201",
        valueInputOption="RAW", body={"values": values}
    ).execute()
    check = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{escaped}'!A1:C201"
    ).execute().get("values", [])
    if len(check) != 201 or check[0] != headers:
        raise RuntimeError("Google Sheets verification failed")
    print("Google Sheets upload verified.")
    print("Rows including header:", len(check))
    print("Updated cells:", result.get("updatedCells"))

if __name__ == "__main__":
    main()
