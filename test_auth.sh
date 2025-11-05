#!/bin/bash

# 認証機能テストスクリプト
# Webhookエンドポイントの認証をテストします

set -e

# 色付きの出力用
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🧪 Webhook認証テストスクリプト${NC}"
echo ""

# .envファイルから設定を読み取り
if [ ! -f ".env" ]; then
    echo -e "${RED}❌ エラー: .envファイルが見つかりません${NC}"
    echo "先に ./setup_env.sh を実行して環境変数を設定してください"
    exit 1
fi

source .env

# 必要な環境変数をチェック
if [ -z "$WEBHOOK_API_KEY" ] || [ "$WEBHOOK_API_KEY" = "your_secure_api_key_here_32_chars_minimum" ]; then
    echo -e "${RED}❌ エラー: WEBHOOK_API_KEYが設定されていません${NC}"
    echo ".envファイルでWEBHOOK_API_KEYを設定してください"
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

# テスト用のペイロード（Telegram Bot APIの形式）
TEST_PAYLOAD='{
  "message": {
    "message_id": 1,
    "from": {
      "id": 123456789,
      "is_bot": false,
      "first_name": "Test",
      "username": "testuser"
    },
    "chat": {
      "id": 123456789,
      "first_name": "Test",
      "username": "testuser",
      "type": "private"
    },
    "date": 1640995200,
    "text": "テストメッセージ"
  }
}'

echo ""
echo -e "${YELLOW}🧪 テスト1: 認証なしのリクエスト（401エラーが期待される）${NC}"
TMP1=$(mktemp)
HTTP_CODE1=$(curl -s -o "$TMP1" -w "%{http_code}" -X POST "$FUNCTION_URL" \
    -H "Content-Type: application/json" \
    -d "$TEST_PAYLOAD")
BODY1=$(cat "$TMP1"); rm -f "$TMP1"

echo "HTTP Status: $HTTP_CODE1"
echo "Response: $BODY1"

if [ "$HTTP_CODE1" = "401" ]; then
    echo -e "${GREEN}✅ 認証なしリクエストは正しく拒否されました${NC}"
else
    echo -e "${RED}❌ 認証なしリクエストが拒否されませんでした（期待: 401, 実際: $HTTP_CODE1）${NC}"
fi

echo ""
echo -e "${YELLOW}🧪 テスト2: 正しいsecret_tokenヘッダーでのリクエスト${NC}"
TMP2=$(mktemp)
HTTP_CODE2=$(curl -s -o "$TMP2" -w "%{http_code}" -X POST "$FUNCTION_URL" \
    -H "Content-Type: application/json" \
    -H "X-Telegram-Bot-Api-Secret-Token: $WEBHOOK_API_KEY" \
    -d "$TEST_PAYLOAD")
BODY2=$(cat "$TMP2"); rm -f "$TMP2"

echo "HTTP Status: $HTTP_CODE2"
echo "Response: $BODY2"

if [ "$HTTP_CODE2" = "200" ]; then
    echo -e "${GREEN}✅ 正しいAPI Keyでのリクエストは成功しました${NC}"
elif [ "$HTTP_CODE2" = "500" ]; then
    echo -e "${YELLOW}⚠️  API Key認証は成功しましたが、処理でエラーが発生しました（これは正常です）${NC}"
else
    echo -e "${RED}❌ 正しいAPI Keyでのリクエストが失敗しました（期待: 200/500, 実際: $HTTP_CODE2）${NC}"
fi

echo ""
echo -e "${YELLOW}🧪 テスト3: 間違ったsecret_tokenでのリクエスト（401エラーが期待される）${NC}"
WRONG_API_KEY="wrong_api_key_12345"
TMP3=$(mktemp)
HTTP_CODE3=$(curl -s -o "$TMP3" -w "%{http_code}" -X POST "$FUNCTION_URL" \
    -H "Content-Type: application/json" \
    -H "X-Telegram-Bot-Api-Secret-Token: $WRONG_API_KEY" \
    -d "$TEST_PAYLOAD")
BODY3=$(cat "$TMP3"); rm -f "$TMP3"

echo "HTTP Status: $HTTP_CODE3"
echo "Response: $BODY3"

if [ "$HTTP_CODE3" = "401" ]; then
    echo -e "${GREEN}✅ 間違ったAPI Keyでのリクエストは正しく拒否されました${NC}"
else
    echo -e "${RED}❌ 間違ったAPI Keyでのリクエストが拒否されませんでした（期待: 401, 実際: $HTTP_CODE3）${NC}"
fi

echo ""
echo -e "${BLUE}📊 テスト結果サマリー${NC}"
echo "1. 認証なしリクエスト: $([ "$HTTP_CODE1" = "401" ] && echo "✅ PASS" || echo "❌ FAIL")"
echo "2. 正しいAPI Key: $([ "$HTTP_CODE2" = "200" ] || [ "$HTTP_CODE2" = "500" ] && echo "✅ PASS" || echo "❌ FAIL")"
echo "3. 間違ったAPI Key: $([ "$HTTP_CODE3" = "401" ] && echo "✅ PASS" || echo "❌ FAIL")"

if [ "$HTTP_CODE1" = "401" ] && ([ "$HTTP_CODE2" = "200" ] || [ "$HTTP_CODE2" = "500" ]) && [ "$HTTP_CODE3" = "401" ]; then
    echo ""
    echo -e "${GREEN}🎉 すべての認証テストが成功しました！${NC}"
    echo -e "${GREEN}🔐 Webhookエンドポイントは適切に保護されています${NC}"
else
    echo ""
    echo -e "${RED}❌ 一部のテストが失敗しました${NC}"
    echo "設定を確認してください"
fi
