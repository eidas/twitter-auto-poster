"""
Controller: 投稿リクエストを受け取り、画像URLのダウンロードを行ったうえで core を呼び出す。
"""

import argparse
import os
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

import core

load_dotenv(Path(__file__).parent.parent / "config" / ".env")
load_dotenv()

TEMP_IMAGE_DIR = os.getenv("TEMP_IMAGE_DIR", "/tmp/twitter-auto-poster/images")


def _download_image(url: str, dest_dir: str) -> str:
    """URL から画像をダウンロードしてパスを返す。"""
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    suffix = Path(urlparse(url).path).suffix or ".jpg"
    with tempfile.NamedTemporaryFile(dir=dest_dir, suffix=suffix, delete=False) as f:
        dest = f.name
    with httpx.Client(follow_redirects=True, timeout=30) as client:
        response = client.get(url)
        response.raise_for_status()
        Path(dest).write_bytes(response.content)
    return dest


def handle_post_request(
    text: str,
    image_urls: list[str] | None = None,
    image_files: list[str] | None = None,
    schedule_time: datetime | None = None,
    dry_run: bool = False,
):
    """
    投稿リクエストを処理する。
    image_urls が指定された場合はダウンロードして一時ファイルに保存し core に渡す。
    """
    downloaded: list[str] = []
    try:
        all_images: list[str] = list(image_files or [])

        if image_urls:
            for url in image_urls:
                path = _download_image(url, TEMP_IMAGE_DIR)
                downloaded.append(path)
            all_images = downloaded + all_images

        images = all_images if all_images else None

        if schedule_time:
            core.post_tweet_scheduled(
                text=text,
                images=images,
                schedule_time=schedule_time,
                dry_run=dry_run,
            )
        else:
            core.post_tweet(text=text, images=images, dry_run=dry_run)
    finally:
        for path in downloaded:
            try:
                Path(path).unlink(missing_ok=True)
            except Exception:
                pass


def _parse_args():
    parser = argparse.ArgumentParser(description="投稿コントローラ")
    parser.add_argument("--text", required=True, help="投稿テキスト")
    parser.add_argument("--image-urls", nargs="*", help="画像URL（最大4件）")
    parser.add_argument("--image-files", nargs="*", help="画像ファイルパス（最大4件）")
    parser.add_argument("--schedule", help='予約投稿日時 (例: "2026-06-03 10:00")')
    parser.add_argument("--dry-run", action="store_true", help="動作確認モード")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    schedule_time = None
    if args.schedule:
        schedule_time = datetime.strptime(args.schedule, "%Y-%m-%d %H:%M")

    handle_post_request(
        text=args.text,
        image_urls=args.image_urls,
        image_files=args.image_files,
        schedule_time=schedule_time,
        dry_run=args.dry_run,
    )
