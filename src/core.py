"""
Core: Playwright で既存 Chrome (CDP) を操作し X.com に投稿する。
即時投稿・予約投稿の両方に対応。
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

load_dotenv(Path(__file__).parent.parent / "config" / ".env")
load_dotenv()

CDP_URL = os.getenv("CDP_URL", "http://localhost:9222")

TWEET_BUTTON_SELECTOR = '[data-testid="tweetButtonInline"], [data-testid="tweetButton"]'
TWEET_TEXTAREA_SELECTOR = '[data-testid="tweetTextarea_0"]'


def connect_chrome(cdp_url: str = CDP_URL):
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(cdp_url)
    except Exception as e:
        pw.stop()
        raise RuntimeError(
            f"Chrome に接続できませんでした ({cdp_url})。"
            " デバッグモードで Chrome が起動しているか確認してください。"
        ) from e
    return pw, browser


def _get_or_create_context(browser):
    contexts = browser.contexts
    if contexts:
        return contexts[0]
    return browser.new_context()


def _open_x_compose(page):
    page.goto("https://x.com/compose/tweet", wait_until="domcontentloaded")
    try:
        page.wait_for_selector(TWEET_TEXTAREA_SELECTOR, timeout=15000)
    except PlaywrightTimeoutError:
        # ログイン画面にリダイレクトされた可能性
        raise RuntimeError(
            "X.com の投稿フォームが見つかりません。Chrome でログイン済みか確認してください。"
        )


def _fill_text(page, text: str):
    textarea = page.locator(TWEET_TEXTAREA_SELECTOR).first
    textarea.click()
    textarea.fill(text)


def _attach_images(page, image_paths: list[str]):
    if not image_paths:
        return
    file_input = page.locator('input[data-testid="fileInput"]').first
    file_input.set_input_files(image_paths)
    # 画像プレビューが表示されるまで待機
    page.wait_for_selector('[data-testid="attachments"]', timeout=20000)


def post_tweet(text: str, images: list[str] | None = None, dry_run: bool = False):
    """即時投稿。dry_run=True のときは投稿ボタンを押さない。"""
    pw, browser = connect_chrome()
    try:
        context = _get_or_create_context(browser)
        page = context.new_page()
        try:
            _open_x_compose(page)
            _fill_text(page, text)
            if images:
                _attach_images(page, images)
            if dry_run:
                print("[dry-run] 投稿内容を確認しました。投稿は行いません。")
                return
            page.locator(TWEET_BUTTON_SELECTOR).first.click()
            # 投稿後にコンポーザが閉じるまで待機
            page.wait_for_selector(TWEET_TEXTAREA_SELECTOR, state="detached", timeout=15000)
            print("投稿しました。")
        finally:
            page.close()
    finally:
        browser.close()
        pw.stop()


def post_tweet_scheduled(
    text: str,
    images: list[str] | None = None,
    schedule_time: datetime | None = None,
    dry_run: bool = False,
):
    """X.com UI の予約投稿機能を使って予約投稿する。"""
    if schedule_time is None:
        raise ValueError("schedule_time を指定してください。")

    pw, browser = connect_chrome()
    try:
        context = _get_or_create_context(browser)
        page = context.new_page()
        try:
            _open_x_compose(page)
            _fill_text(page, text)
            if images:
                _attach_images(page, images)

            # 予約投稿ボタン（時計アイコン）をクリック
            schedule_btn = page.locator('[data-testid="scheduledTweetButton"]')
            schedule_btn.click()
            page.wait_for_selector('[data-testid="datePicker"]', timeout=10000)

            # 日付・時刻を入力
            _fill_schedule_datetime(page, schedule_time)

            # 「確認」ボタン
            page.locator('[data-testid="scheduleConfirmButton"]').click()
            page.wait_for_selector('[data-testid="datePicker"]', state="detached", timeout=10000)

            if dry_run:
                print(f"[dry-run] 予約内容を確認しました ({schedule_time})。投稿は行いません。")
                return

            page.locator(TWEET_BUTTON_SELECTOR).first.click()
            page.wait_for_selector(TWEET_TEXTAREA_SELECTOR, state="detached", timeout=15000)
            print(f"予約投稿しました: {schedule_time}")
        finally:
            page.close()
    finally:
        browser.close()
        pw.stop()


def _fill_schedule_datetime(page, dt: datetime):
    """予約投稿ダイアログに日時を入力する。"""
    # 月・日・年・時・分・AM/PM の各フィールドを順に操作
    # X.com の UI は select 要素で月/日/年、input で時/分を提供している
    selectors = {
        "month": '[data-testid="month"]',
        "day": '[data-testid="day"]',
        "year": '[data-testid="year"]',
        "hours": '[data-testid="hours"]',
        "minutes": '[data-testid="minutes"]',
        "amPm": '[data-testid="amPm"]',
    }

    page.locator(selectors["month"]).select_option(str(dt.month))
    page.locator(selectors["day"]).select_option(str(dt.day))
    page.locator(selectors["year"]).select_option(str(dt.year))

    hour_12 = dt.hour % 12 or 12
    page.locator(selectors["hours"]).select_option(str(hour_12))
    page.locator(selectors["minutes"]).select_option(f"{dt.minute:02d}")
    page.locator(selectors["amPm"]).select_option("AM" if dt.hour < 12 else "PM")


def _parse_args():
    parser = argparse.ArgumentParser(description="X.com への投稿を実行する")
    parser.add_argument("--text", required=True, help="投稿テキスト")
    parser.add_argument("--images", nargs="*", help="画像ファイルパス（最大4枚）")
    parser.add_argument("--schedule", help='予約投稿日時 (例: "2026-06-03 10:00")')
    parser.add_argument("--dry-run", action="store_true", help="投稿ボタンを押さずに動作確認")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    schedule_time = None
    if args.schedule:
        schedule_time = datetime.strptime(args.schedule, "%Y-%m-%d %H:%M")

    if schedule_time:
        post_tweet_scheduled(
            text=args.text,
            images=args.images,
            schedule_time=schedule_time,
            dry_run=args.dry_run,
        )
    else:
        post_tweet(text=args.text, images=args.images, dry_run=args.dry_run)
