# Telegram Image Processor for Obsidian

Google Cloud Functionsを使用して、Telegram Botから受信した画像を処理し、Obsidianのデイリーノートに自動追記するシステムです。

## 機能

- Telegram Bot APIからのWebhookを受け取り
- **Webhook secret_token によるセキュアなアクセス制御**
- 画像をダウンロードして圧縮・AVIF形式に変換（5回まで再試行）
- テキストメッセージの場合はメモとしてデイリーノートに追記（````memo_HHMM.YYYY-MM-DD`形式）
- WebDAVサーバー（Infinicloud等）にアップロード
- ObsidianのデイリーノートにMarkdownリンクを自動追記
- 複数ユーザー対応（最大5ユーザー、各ユーザーごとに異なるWebDAV/Obsidian設定を適用）

## セキュリティ機能

- **Telegramのsecret_token**: Webhook設定の`secret_token`により、Telegram からの配信時に `X-Telegram-Bot-Api-Secret-Token` ヘッダーが付与され、サーバ側で検証します
- **Cloud Runの公開設定 + アプリ側検証**: Cloud Run は未認証アクセスを許可しつつ、アプリ側で secret を必須化
- **タイミング攻撃対策**: セキュアなAPI Key比較

## 必要な環境

- Google Cloud Platform アカウント
- Google Cloud CLI (gcloud) がインストール済み
- Telegram Bot Token
- WebDAVサーバー（Infinicloud等）の認証情報
- Obsidianのデイリーノートファイルパス

## デプロイ手順

### 1. 事前準備

```bash
# Google Cloud CLIでログイン
gcloud auth login

# プロジェクトを設定
gcloud config set project YOUR_PROJECT_ID

# 必要なAPIを有効化
gcloud services enable cloudfunctions.googleapis.com
gcloud services enable cloudbuild.googleapis.com
```

### 2. 関数のデプロイ

```bash
# デプロイスクリプトを実行
./deploy.sh
```

### 3. 環境変数の設定

```bash
# 環境変数設定スクリプトを実行
./set_env_vars.sh
```

### 4. Telegram BotのWebhook設定

```bash
# Webhook設定スクリプトを実行（推奨）
./setup_webhook.sh

# または手動で設定（secret_token を必ず指定）
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
     -d "url=<YOUR_FUNCTION_URL>" \
     -d "secret_token=<YOUR_WEBHOOK_API_KEY>"
```

### 5. Cloud Run の公開設定（未認証アクセスを許可）

```bash
gcloud run services add-iam-policy-binding telegram-image-processor \
  --region=asia-northeast1 \
  --member=allUsers \
  --role=roles/run.invoker
```

## 環境変数

| 変数名 | 説明 | 例 |
|--------|------|-----|
| `TELEGRAM_BOT_TOKEN` | Telegram Bot APIトークン | `123456789:ABCdefGHIjklMNOpqrsTUVwxyz` |
| `WEBHOOK_API_KEY` | **Webhook secret_token（Telegramがヘッダー送信）** | `openssl rand -hex 32` |
| `TELEGRAM_ID` (〜`TELEGRAM_ID_5`) | 振り分け対象のTelegramユーザーID（空は無視） | `123456789` |
| `WEBDAV_URL` (〜`WEBDAV_URL_5`) | WebDAVサーバーのURL | `https://your-domain.com/remote.php/dav/files/username/` |
| `WEBDAV_USERNAME` (〜`WEBDAV_USERNAME_5`) | WebDAVサーバーのユーザー名 | `your_username` |
| `WEBDAV_PASSWORD` (〜`WEBDAV_PASSWORD_5`) | WebDAVサーバーのパスワード | `your_password` |
| `OBSIDIAN_DAILY_NOTE_PATH` (〜`_5`) | デイリーノートのフォルダパス | `/path/to/vault/Daily_Notes` |
| `OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT` (〜`_5`) | ファイル名形式（動的生成）【必須】 | `{year}-{month:02d}-{day:02d}_{weekday}` |
| `OBSIDIAN_IMAGE_FOLDER` | 画像保存フォルダ名（共通） | `Images` |
| `OBSIDIAN_SECTION_HEADING` (〜`_5`) | 追記先セクション見出し | `## Telegramからの画像` |

### 複数ユーザー（最大5パターン）の設定

- `TELEGRAM_ID`（無印）と `_2`〜`_5` を用意
- 各 `TELEGRAM_ID(_n)` が空白の場合はスキップ
- 受信メッセージの送信者IDが一致したセットの `WEBDAV_*` / `OBSIDIAN_*` を自動適用
- 一致しないIDからのメッセージは「対象ID以外からのメッセージです。」と返信し、処理しません

### ファイル名形式について

`OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT`では以下の変数が使用できます：

- `{year}`: 年（4桁）
- `{month}`: 月（1-12）
- `{month:02d}`: 月（2桁ゼロパディング）
- `{day}`: 日（1-31）
- `{day:02d}`: 日（2桁ゼロパディング）
- `{weekday}`: 曜日（日本語：月、火、水、木、金、土、日）

**例：**
- `{year}-{month:02d}-{day:02d}_{weekday}` → `2025-01-16_木.md`
- `{year}年{month}月{day}日_{weekday}曜日` → `2025年1月16日_木曜日.md`
- `{year}{month:02d}{day:02d}_{weekday}` → `20250116_木.md`

## ファイル構成

```
photo2dailynote-pub/
├── main.py                 # メイン関数（API Key認証付き）
├── p2dn/                   # パッケージモジュール
│   ├── __init__.py
│   ├── config.py           # 設定管理
│   ├── image.py            # 画像処理（圧縮・AVIF変換）
│   ├── note.py             # Obsidianノート操作
│   ├── telegram.py         # Telegram Bot API連携
│   └── webdav.py           # WebDAV操作
├── requirements.txt        # Python依存関係
├── deploy.sh               # デプロイスクリプト
├── quick_deploy.sh         # クイックデプロイスクリプト
├── setup_webhook.sh        # Webhook設定スクリプト
├── test_auth.sh            # 認証機能テストスクリプト
├── set_env_vars.sh         # 環境変数設定スクリプト
├── setup_env.sh            # 環境セットアップスクリプト
├── env.example             # 環境変数テンプレート
├── LICENSE                 # ライセンスファイル
├── SECURITY_UPGRADE_REPORT.md # セキュリティアップグレードレポート
└── README.md               # このファイル
```

## 使用方法

### 画像の送信
1. Telegram Botに画像を送信
2. 画像が自動的に処理され、WebDAVにアップロード
3. ObsidianのデイリーノートにMarkdownリンクが追記される

### テキストメモの送信
1. Telegram Botにテキストメッセージを送信
2. メッセージがデイリーノートに````memo_HHMM.YYYY-MM-DD`形式のコードブロックとして追記される
3. タイムスタンプと共に保存されるため、時系列での記録が可能

## トラブルシューティング

### デプロイエラー
- Google Cloud CLIが最新版か確認
- プロジェクトIDが正しく設定されているか確認
- 必要なAPIが有効化されているか確認

### 環境変数エラー
- すべての必須環境変数が設定されているか確認
- 値に特殊文字が含まれていないか確認

### 関数実行エラー
- Cloud Functionsのログを確認
- WebDAVサーバーへの接続が可能か確認
- Obsidianファイルパスが正しいか確認

### 認証エラー
- Telegram 側の Webhook に `secret_token` が設定されているか
- 環境変数 `WEBHOOK_API_KEY` と一致しているか
- Cloud Run の `roles/run.invoker` が `allUsers` に付与されているか

## 認証機能のテスト

```bash
# 認証機能をテスト
./test_auth.sh
```

このスクリプトは以下のテストを実行します：
- 認証なしリクエスト（401エラーが期待される）
- 正しいAPI Keyでのリクエスト（200/500レスポンスが期待される）
- 間違ったAPI Keyでのリクエスト（401エラーが期待される）

## ログの確認

```bash
# 関数のログを確認
gcloud functions logs read telegram-image-processor --region=asia-northeast1
```

## 関数の削除

```bash
# 関数を削除
gcloud functions delete telegram-image-processor --region=asia-northeast1
```
