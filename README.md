# twitter-auto-poster

X API を使わず、Chrome を Playwright で操作して X.com に自動投稿するシステム。

## 構成

```
src/
  core.py         Playwright × Chrome CDP 操作、即時投稿・予約投稿
  controller.py   画像URLダウンロード → core 呼び出し
  requester.py    Google Spreadsheet 読み取り → controller 呼び出し
scripts/
  launch_chrome.sh  Chrome デバッグモード起動スクリプト
config/
  .env.example    設定テンプレート
```

## セットアップ

### 1. 依存パッケージのインストール

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Chrome をデバッグモードで起動

```bash
bash scripts/launch_chrome.sh
```

起動後、Chrome で x.com にログインしておく。

### 3. 設定ファイルの作成

```bash
cp config/.env.example config/.env
```

`config/.env` を編集して各値を設定する:

| 変数 | 説明 |
|---|---|
| `CDP_URL` | Chrome デバッグポートの URL（デフォルト: `http://localhost:9222`） |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | サービスアカウント JSON ファイルのパス |
| `SPREADSHEET_ID` | Google Spreadsheet の ID（URL の `/d/` 以降） |
| `SHEET_NAME` | シート名（デフォルト: `Schedule`） |
| `TEMP_IMAGE_DIR` | 画像ダウンロード一時ディレクトリ |

### 4. Google Spreadsheet の準備

シートの1行目をヘッダーとして以下の列を作成する:

| A: post_id | B: scheduled_at | C: text | D: image_url_1 | E: image_url_2 | F: image_url_3 | G: image_url_4 | H: status | I: executed_at | J: error_detail |
|---|---|---|---|---|---|---|---|---|---|

- `scheduled_at`: `YYYY-MM-DD HH:MM` 形式
- `status`: `pending` / `processing` / `done` / `error`
- 画像URL は最大4件（空欄可）

## 使い方

### 手動即時投稿（core 直接）

```bash
cd src
python core.py --text "投稿テキスト"
python core.py --text "投稿テキスト" --images /path/to/image.jpg
python core.py --text "テスト" --dry-run   # 動作確認（投稿しない）
```

### 手動即時投稿（controller 経由・画像URLあり）

```bash
cd src
python controller.py --text "投稿テキスト" --image-urls https://example.com/image.jpg
```

### 予約投稿

```bash
cd src
python controller.py --text "投稿テキスト" --schedule "2026-06-03 10:00"
```

### Spreadsheet から投稿（requester）

```bash
cd src
python requester.py
```

## launchd による定期実行（macOS）

`~/Library/LaunchAgents/com.twitter-auto-poster.requester.plist` を作成:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.twitter-auto-poster.requester</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>/path/to/twitter-auto-poster/src/requester.py</string>
  </array>
  <key>StartInterval</key>
  <integer>300</integer>
  <key>StandardOutPath</key>
  <string>/tmp/twitter-auto-poster/requester.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/twitter-auto-poster/requester-error.log</string>
  <key>RunAtLoad</key>
  <true/>
</dict>
</plist>
```

登録:

```bash
launchctl load ~/Library/LaunchAgents/com.twitter-auto-poster.requester.plist
```
