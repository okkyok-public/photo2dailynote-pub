#!/bin/bash

# Telegram Bot Webhook設定スクリプト
# API Key認証付きでWebhookを設定します

set -e

# 色付きの出力用
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🔗 Telegram Bot Webhook設定スクリプト${NC}"
echo ""

# .envファイルから設定を読み取り
if [ ! -f ".env" ]; then
    echo -e "${RED}❌ エラー: .envファイルが見つかりません${NC}"
    echo "先に ./setup_env.sh を実行して環境変数を設定してください"
    exit 1
fi

# 環境変数を読み取り
source .env

# 必要な環境変数をチェック
if [ -z "$TELEGRAM_BOT_TOKEN" ] || [ "$TELEGRAM_BOT_TOKEN" = "your_bot_token_here" ]; then
    echo -e "${RED}❌ エラー: TELEGRAM_BOT_TOKENが設定されていません${NC}"
    echo ".envファイルでTELEGRAM_BOT_TOKENを設定してください"
    exit 1
fi

if [ -z "$WEBHOOK_API_KEY" ] || [ "$WEBHOOK_API_KEY" = "your_secure_api_key_here_32_chars_minimum" ]; then
    echo -e "${RED}❌ エラー: WEBHOOK_API_KEYが設定されていません${NC}"
    echo ".envファイルでWEBHOOK_API_KEYを設定してください"
    echo "例: openssl rand -hex 32 で生成"
    exit 1
fi

# Google Cloud FunctionsのURLを取得
echo -e "${YELLOW}📡 Cloud FunctionsのURLを取得中...${NC}"
FUNCTION_URL=$(gcloud functions describe telegram-image-processor --region=asia-northeast1 --format="value(serviceConfig.uri)" 2>/dev/null)

if [ -z "$FUNCTION_URL" ]; then
    echo -e "${RED}❌ エラー: Cloud FunctionsのURLを取得できませんでした${NC}"
    echo "先に ./deploy.sh を実行して関数をデプロイしてください"
    exit 1
fi

echo -e "${GREEN}✅ 関数URL: $FUNCTION_URL${NC}"

# Webhookを設定
echo -e "${YELLOW}🔗 Webhookを設定中...${NC}"
echo "Bot Token: ${TELEGRAM_BOT_TOKEN:0:10}..."
echo "API Key: ${WEBHOOK_API_KEY:0:10}..."

# Webhook設定のリクエスト
RESPONSE=$(curl -s -X POST "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/setWebhook" \
    -d "url=$FUNCTION_URL" \
    -d "secret_token=$WEBHOOK_API_KEY")

echo "Response: $RESPONSE"

# レスポンスをチェック
if echo "$RESPONSE" | grep -q '"ok":true'; then
    echo -e "${GREEN}✅ Webhook設定が完了しました！${NC}"
    echo ""
    echo -e "${YELLOW}📝 次のステップ:${NC}"
    echo "1. Telegram Botに画像を送信してテストしてください"
    echo "2. Obsidianでデイリーノートを確認してください"
    echo ""
    echo -e "${GREEN}🔐 セキュリティ情報:${NC}"
    echo "- WebhookはAPI Key認証で保護されています"
    echo "- 不正なリクエストは拒否されます"
else
    echo -e "${RED}❌ Webhook設定に失敗しました${NC}"
    echo "レスポンス: $RESPONSE"
    exit 1
fi
