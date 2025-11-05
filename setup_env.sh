#!/bin/bash

# 環境変数セットアップスクリプト
# env.exampleを参考に環境変数を設定します

set -e

# 色付きの出力用
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🔧 環境変数セットアップ${NC}"
echo ""

# env.exampleファイルの存在確認
if [ ! -f "env.example" ]; then
    echo -e "${RED}❌ エラー: env.example ファイルが見つかりません${NC}"
    exit 1
fi

# .envファイルが既に存在するかチェック
if [ -f ".env" ]; then
    echo -e "${YELLOW}⚠️  .env ファイルが既に存在します${NC}"
    read -p "上書きしますか？ (y/N): " overwrite
    if [[ ! $overwrite =~ ^[Yy]$ ]]; then
        echo -e "${YELLOW}⚠️  セットアップをキャンセルしました${NC}"
        exit 0
    fi
fi

echo -e "${GREEN}📋 env.example を .env にコピーしています...${NC}"
cp env.example .env

echo -e "${GREEN}✅ .env ファイルが作成されました${NC}"
echo ""
echo -e "${YELLOW}📝 次のステップ:${NC}"
echo "1. .env ファイルを編集して、実際の値を設定してください"
echo "2. 以下のコマンドで環境変数を確認できます:"
echo "   cat .env"
echo ""
echo -e "${BLUE}💡 ヒント:${NC}"
echo "- Telegram Bot Token: @BotFather から取得"
echo "- WebDAV URL: Infinicloud や Nextcloud の設定を確認"
echo "- Obsidian パス: 実際のファイルパスを設定"
echo ""
echo -e "${GREEN}🎉 セットアップが完了しました！${NC}"
