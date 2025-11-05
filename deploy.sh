#!/bin/bash

# Google Cloud Functions デプロイスクリプト
# Telegram Bot Webhook用の画像処理関数をデプロイします

set -e  # エラーが発生したらスクリプトを終了

# 設定変数（必要に応じて変更してください）
FUNCTION_NAME="telegram-image-processor"
REGION="asia-northeast1"  # 東京リージョン
RUNTIME="python311"
ENTRY_POINT="telegram_webhook"
MEMORY="512MB"
TIMEOUT="540s"
MAX_INSTANCES="10"

# 色付きの出力用
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Google Cloud Functions デプロイを開始します...${NC}"

# 現在のディレクトリを確認
if [ ! -f "main.py" ] || [ ! -f "requirements.txt" ]; then
    echo -e "${RED}❌ エラー: main.py または requirements.txt が見つかりません${NC}"
    echo "このスクリプトはプロジェクトのルートディレクトリから実行してください"
    exit 1
fi

# Google Cloud CLIがインストールされているかチェック
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}❌ エラー: Google Cloud CLI (gcloud) がインストールされていません${NC}"
    echo "https://cloud.google.com/sdk/docs/install からインストールしてください"
    exit 1
fi

# 認証状態をチェック
echo -e "${YELLOW}🔐 認証状態を確認中...${NC}"
if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
    echo -e "${YELLOW}⚠️  認証が必要です。Googleアカウントでログインしてください${NC}"
    gcloud auth login
fi

# プロジェクトIDを取得
PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ]; then
    echo -e "${RED}❌ エラー: デフォルトプロジェクトが設定されていません${NC}"
    echo "以下のコマンドでプロジェクトを設定してください:"
    echo "gcloud config set project YOUR_PROJECT_ID"
    exit 1
fi

echo -e "${GREEN}✅ プロジェクト: $PROJECT_ID${NC}"

# .envファイルを読み取って環境変数を設定
echo -e "${YELLOW}📋 .envファイルを読み取り中...${NC}"
if [ -f ".env" ]; then
    echo -e "${GREEN}✅ .envファイルが見つかりました${NC}"
    
    # .envファイルから環境変数を読み取り
    ENV_VARS=""
    while IFS= read -r line || [ -n "$line" ]; do
        # コメント行と空行をスキップ
        if [[ "$line" =~ ^[[:space:]]*# ]] || [[ -z "${line// }" ]]; then
            continue
        fi
        
        # KEY=VALUE形式の行を処理
        if [[ "$line" =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; then
            if [ -n "$ENV_VARS" ]; then
                ENV_VARS="$ENV_VARS,$line"
            else
                ENV_VARS="$line"
            fi
        fi
    done < .env
    
    echo -e "${GREEN}✅ 環境変数を読み取りました${NC}"
    echo "設定された環境変数:"
    echo "$ENV_VARS" | tr ',' '\n' | sed 's/=.*/=***/' | head -10
    if [ $(echo "$ENV_VARS" | tr ',' '\n' | wc -l) -gt 10 ]; then
        echo "... (他 $(($(echo "$ENV_VARS" | tr ',' '\n' | wc -l) - 10)) 個)"
    fi
else
    echo -e "${YELLOW}⚠️  .envファイルが見つかりません。デフォルト値を使用します${NC}"
    ENV_VARS="TELEGRAM_BOT_TOKEN=your_bot_token_here,WEBHOOK_API_KEY=your_secure_api_key_here,WEBDAV_URL=your_webdav_url_here,WEBDAV_USERNAME=your_username_here,WEBDAV_PASSWORD=your_password_here,OBSIDIAN_DAILY_NOTE_PATH=your_folder_path_here,OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT={year}-{month:02d}-{day:02d}_{weekday},OBSIDIAN_IMAGE_FOLDER=Images,OBSIDIAN_SECTION_HEADING=## Telegramからの画像"
fi

# 必要なAPIを有効化
echo -e "${YELLOW}🔧 必要なAPIを有効化中...${NC}"
gcloud services enable cloudfunctions.googleapis.com
gcloud services enable cloudbuild.googleapis.com
gcloud services enable run.googleapis.com
gcloud services enable iamcredentials.googleapis.com

# 関数をデプロイ
echo -e "${YELLOW}📦 関数をデプロイ中...${NC}"
echo "関数名: $FUNCTION_NAME"
echo "リージョン: $REGION"
echo "ランタイム: $RUNTIME"

gcloud functions deploy $FUNCTION_NAME \
    --gen2 \
    --runtime=$RUNTIME \
    --region=$REGION \
    --source=. \
    --entry-point=$ENTRY_POINT \
    --memory=$MEMORY \
    --timeout=$TIMEOUT \
    --max-instances=$MAX_INSTANCES \
    --trigger-http \
    --set-env-vars="$ENV_VARS"

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ デプロイが完了しました！${NC}"
    
    # 関数のURLを取得
    FUNCTION_URL=$(gcloud functions describe $FUNCTION_NAME --region=$REGION --format="value(serviceConfig.uri)")
    echo -e "${GREEN}🌐 関数のURL: $FUNCTION_URL${NC}"

    # Cloud Run(Gen2) のInvoker権限を限定付与（現在のユーザー）
    CURRENT_USER=$(gcloud config get-value account 2>/dev/null)
    if [ -n "$CURRENT_USER" ]; then
        echo -e "${YELLOW}🔐 Cloud Run Invoker権限を現在のユーザーに付与: $CURRENT_USER${NC}"
        gcloud run services add-iam-policy-binding $FUNCTION_NAME \
            --region=$REGION --platform=managed \
            --member=user:$CURRENT_USER \
            --role=roles/run.invoker >/dev/null || true
    fi

    # 公開アクセス(allUsers)を削除（存在する場合）
    gcloud run services remove-iam-policy-binding $FUNCTION_NAME \
        --region=$REGION --platform=managed \
        --member=allUsers \
        --role=roles/run.invoker >/dev/null 2>&1 || true
    
    echo ""
    if [ -f ".env" ]; then
        echo -e "${GREEN}✅ .envファイルの環境変数が正常に設定されました${NC}"
    else
        echo -e "${YELLOW}⚠️  デフォルト値が使用されています${NC}"
    fi
    
    echo ""
    echo -e "${YELLOW}📝 次のステップ:${NC}"
    echo "1. Telegram BotのWebhookを設定してください（API Key認証付き）:"
    echo "   curl -X POST \"https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook\" \\"
    echo "        -H \"Authorization: Bearer <YOUR_WEBHOOK_API_KEY>\" \\"
    echo "        -d \"url=$FUNCTION_URL\""
    echo ""
    echo "2. 関数をテストしてください:"
    echo "   Telegram Botに画像を送信して動作を確認"
    echo ""
    echo -e "${GREEN}🔐 セキュリティ:${NC}"
    echo "- 関数はAPI Key認証で保護されています"
    echo "- 公開アクセスは無効化されています"
    echo "- WEBHOOK_API_KEY環境変数を適切に設定してください"
    
else
    echo -e "${RED}❌ デプロイに失敗しました${NC}"
    exit 1
fi
