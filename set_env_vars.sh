#!/bin/bash

# 環境変数設定スクリプト
# Google Cloud Functionsの環境変数を安全に設定します

set -e

# 設定変数
FUNCTION_NAME="telegram-image-processor"
REGION="asia-northeast1"

# 色付きの出力用
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🔧 Google Cloud Functions 環境変数設定${NC}"
echo ""

# 現在の環境変数を表示
echo -e "${YELLOW}📋 現在の環境変数:${NC}"
gcloud functions describe $FUNCTION_NAME --region=$REGION --format="value(serviceConfig.environmentVariables)" 2>/dev/null || echo "関数が見つかりません"

echo ""
echo -e "${YELLOW}⚠️  注意: このスクリプトは対話的に環境変数を設定します${NC}"
echo ""

# 各環境変数を順番に設定
declare -A env_vars=(
    ["TELEGRAM_BOT_TOKEN"]="Telegram Bot APIトークン"
    ["WEBDAV_URL"]="WebDAVサーバーのURL (例: https://your-domain.com/remote.php/dav/files/username/)"
    ["WEBDAV_USERNAME"]="WebDAVサーバーのユーザー名"
    ["WEBDAV_PASSWORD"]="WebDAVサーバーのパスワード"
    ["OBSIDIAN_DAILY_NOTE_PATH"]="Obsidianデイリーノートのフォルダパス (例: /path/to/vault/Daily_Notes)"
    ["OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT"]="ファイル名形式【必須】 (例: {year}-{month:02d}-{day:02d}_{weekday})"
    ["OBSIDIAN_IMAGE_FOLDER"]="画像ファイルを保存するフォルダ名 (デフォルト: Images)"
    ["OBSIDIAN_SECTION_HEADING"]="リンクを追記するセクションの見出し (デフォルト: ## Telegramからの画像)"
)

# 環境変数を収集
declare -A new_env_vars

for key in "${!env_vars[@]}"; do
    description="${env_vars[$key]}"
    echo -e "${BLUE}📝 $key${NC}"
    echo "説明: $description"
    
    # デフォルト値を設定
    default_value=""
    case $key in
        "OBSIDIAN_SECTION_HEADING")
            default_value="## Telegramからの画像"
            ;;
        "OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT")
            default_value="{year}-{month:02d}-{day:02d}_{weekday}"
            ;;
        "OBSIDIAN_IMAGE_FOLDER")
            default_value="Images"
            ;;
    esac
    
    if [ -n "$default_value" ]; then
        echo -n "デフォルト値: $default_value"
        read -p " (Enterでデフォルト値を使用): " input_value
        if [ -z "$input_value" ]; then
            new_env_vars[$key]="$default_value"
        else
            new_env_vars[$key]="$input_value"
        fi
    else
        read -p "値を入力してください: " input_value
        if [ -n "$input_value" ]; then
            new_env_vars[$key]="$input_value"
        elif [ "$key" = "OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT" ]; then
            echo -e "${RED}❌ エラー: OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT は必須項目です${NC}"
            exit 1
        fi
    fi
    echo ""
done

# 設定を確認
echo -e "${YELLOW}📋 設定内容を確認:${NC}"
for key in "${!new_env_vars[@]}"; do
    value="${new_env_vars[$key]}"
    if [ "$key" = "WEBDAV_PASSWORD" ] || [ "$key" = "TELEGRAM_BOT_TOKEN" ]; then
        # パスワードやトークンは隠す
        echo "$key: ${value:0:4}****"
    else
        echo "$key: $value"
    fi
done

echo ""
read -p "この設定で続行しますか？ (y/N): " confirm

if [[ $confirm =~ ^[Yy]$ ]]; then
    echo -e "${YELLOW}🔄 環境変数を更新中...${NC}"
    
    # 環境変数を構築
    env_vars_string=""
    for key in "${!new_env_vars[@]}"; do
        value="${new_env_vars[$key]}"
        if [ -n "$env_vars_string" ]; then
            env_vars_string="$env_vars_string,$key=$value"
        else
            env_vars_string="$key=$value"
        fi
    done
    
    # 関数を更新
    gcloud functions deploy $FUNCTION_NAME \
        --gen2 \
        --region=$REGION \
        --update-env-vars="$env_vars_string" \
        --quiet
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ 環境変数の設定が完了しました！${NC}"
        
        # 関数のURLを取得
        FUNCTION_URL=$(gcloud functions describe $FUNCTION_NAME --region=$REGION --format="value(serviceConfig.uri)")
        echo -e "${GREEN}🌐 関数のURL: $FUNCTION_URL${NC}"
        
        echo ""
        echo -e "${YELLOW}📝 次のステップ:${NC}"
        echo "1. Telegram BotのWebhookを設定してください:"
        echo "   curl -X POST \"https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook\" \\"
        echo "        -d \"url=$FUNCTION_URL\""
        echo ""
        echo "2. 関数をテストしてください:"
        echo "   curl -X POST \"$FUNCTION_URL\" \\"
        echo "        -H \"Content-Type: application/json\" \\"
        echo "        -d '{\"message\":{\"photo\":[{\"file_id\":\"test\"}]}}'"
        
    else
        echo -e "${RED}❌ 環境変数の設定に失敗しました${NC}"
        exit 1
    fi
else
    echo -e "${YELLOW}⚠️  設定をキャンセルしました${NC}"
    exit 0
fi
