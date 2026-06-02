"""
Requester: Google Spreadsheet の投稿スケジュールを読み取り、
未投稿行を controller に渡して投稿を実行する。
launchd で定期起動される想定（例: 5分ごと）。

Spreadsheet 列構成:
  A: post_id       B: scheduled_at  C: text
  D: image_url_1   E: image_url_2   F: image_url_3  G: image_url_4
  H: status        I: executed_at   J: error_detail
"""

import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

import gspread
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials

import controller

load_dotenv(Path(__file__).parent.parent / "config" / ".env")
load_dotenv()

SPREADSHEET_ID = os.environ["SPREADSHEET_ID"]
SHEET_NAME = os.getenv("SHEET_NAME", "Schedule")
SERVICE_ACCOUNT_JSON = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]

# 列インデックス（1始まり）
COL_POST_ID = 1
COL_SCHEDULED_AT = 2
COL_TEXT = 3
COL_IMAGE_URL_1 = 4
COL_IMAGE_URL_4 = 7  # D〜G の最後
COL_STATUS = 8
COL_EXECUTED_AT = 9
COL_ERROR_DETAIL = 10

STATUS_PENDING = "pending"
STATUS_DONE = "done"
STATUS_ERROR = "error"


def _get_sheet():
    creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_JSON, scopes=SCOPES)
    client = gspread.authorize(creds)
    return client.open_by_key(SPREADSHEET_ID).worksheet(SHEET_NAME)


def _image_urls_from_row(row: list) -> list[str]:
    """D〜G 列（インデックス 3〜6）から空でない URL を返す。"""
    urls = []
    for i in range(3, 7):  # 0-based: D=3, E=4, F=5, G=6
        val = row[i].strip() if i < len(row) else ""
        if val:
            urls.append(val)
    return urls


def run():
    sheet = _get_sheet()
    rows = sheet.get_all_values()
    if not rows:
        return

    header = rows[0]
    now = datetime.now()

    for row_idx, row in enumerate(rows[1:], start=2):  # 1-based, skip header
        # 列が足りない場合は右側を空文字で補完
        row = row + [""] * (COL_ERROR_DETAIL - len(row))

        status = row[COL_STATUS - 1].strip()
        if status != STATUS_PENDING:
            continue

        scheduled_at_str = row[COL_SCHEDULED_AT - 1].strip()
        try:
            scheduled_at = datetime.strptime(scheduled_at_str, "%Y-%m-%d %H:%M")
        except ValueError:
            # 日時フォーマット不正はスキップ
            sheet.update_cell(row_idx, COL_STATUS, STATUS_ERROR)
            sheet.update_cell(row_idx, COL_EXECUTED_AT, now.strftime("%Y-%m-%d %H:%M:%S"))
            sheet.update_cell(row_idx, COL_ERROR_DETAIL, f"日時フォーマット不正: {scheduled_at_str!r}")
            continue

        if scheduled_at > now:
            continue  # まだ投稿時刻ではない

        text = row[COL_TEXT - 1]
        image_urls = _image_urls_from_row(row)

        # 投稿前に processing としてマーク（二重投稿防止）
        sheet.update_cell(row_idx, COL_STATUS, "processing")

        try:
            controller.handle_post_request(
                text=text,
                image_urls=image_urls if image_urls else None,
            )
            sheet.update_cell(row_idx, COL_STATUS, STATUS_DONE)
            sheet.update_cell(row_idx, COL_EXECUTED_AT, now.strftime("%Y-%m-%d %H:%M:%S"))
        except Exception:
            err = traceback.format_exc()
            sheet.update_cell(row_idx, COL_STATUS, STATUS_ERROR)
            sheet.update_cell(row_idx, COL_EXECUTED_AT, now.strftime("%Y-%m-%d %H:%M:%S"))
            sheet.update_cell(row_idx, COL_ERROR_DETAIL, err[:1000])
            print(f"[ERROR] row {row_idx}: {err}", file=sys.stderr)


if __name__ == "__main__":
    run()
