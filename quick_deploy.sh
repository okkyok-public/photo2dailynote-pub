#!/bin/bash

# クイックデプロイスクリプト
# 環境変数設定からデプロイまで一括実行

set -e

# 色付きの出力用
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🚀 クイックデプロイを開始します${NC}"
echo ""

# 1. 環境変数セットアップ
echo -e "${YELLOW}📋 ステップ 1: 環境変数セットアップ${NC}"
if [ ! -f ".env" ]; then
    echo -e "${GREEN}📝 .env ファイルを作成中...${NC}"
    ./setup_env.sh
    echo ""
    echo -e "${YELLOW}⚠️  .env ファイルを編集して、実際の値を設定してください${NC}"
    echo "編集が完了したら、Enterキーを押してください..."
    read
else
    echo -e "${GREEN}✅ .env ファイルが既に存在します${NC}"
fi

# 2. 関数のデプロイ
echo -e "${YELLOW}📦 ステップ 2: 関数のデプロイ${NC}"
./deploy.sh

# 3. 環境変数の設定
echo -e "${YELLOW}🔧 ステップ 3: 環境変数の設定${NC}"
./set_env_vars.sh

echo ""
echo -e "${GREEN}🎉 クイックデプロイが完了しました！${NC}"
echo ""
echo -e "${YELLOW}📝 次のステップ:${NC}"
echo "1. Telegram BotのWebhookを設定してください"
echo "2. 関数をテストしてください"
echo "3. Obsidianでデイリーノートを確認してください"
