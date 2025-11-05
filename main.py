import os
import json
import tempfile
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from zoneinfo import ZoneInfo
from webdav3.client import Client

# p2dn modules
from p2dn.telegram import (
    extract_image_file_id as tg_extract_image_file_id,
    download_image as tg_download_image,
    send_message as tg_send_message,
)
from p2dn.image import (
    process_image_to_temp,
    save_image_to_obsidian as local_save_image,
)
from p2dn.note import (
    append_image_link as note_append_image_link,
    append_text_memo as note_append_text_memo,
)

# ログ設定
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

## 画像処理は p2dn.image に移動


def _apply_env_variant_for_sender(telegram_user_id: Optional[int]) -> str:
    """
    送信者のTelegramユーザーIDに応じて、環境変数セットを切り替える。

    戻り値:
      - 'ok'           : 適用成功（対象のIDが見つかり、対応する変数を適用）
      - 'skip'         : いずれの TELEGRAM_ID も未設定（空白）→処理スキップ
      - 'unauthorized' : TELEGRAM_ID群は設定されているが、送信者IDが一致しない
    """
    try:
        suffixes = ['', '_2', '_3', '_4', '_5']
        keys = [
            'WEBDAV_URL',
            'WEBDAV_USERNAME',
            'WEBDAV_PASSWORD',
            'OBSIDIAN_DAILY_NOTE_PATH',
            'OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT',
            'OBSIDIAN_SECTION_HEADING',
        ]

        # 設定されている TELEGRAM_ID を収集（空は無視）
        configured: list[tuple[str, str]] = []  # (suffix, telegram_id_str)
        for sfx in suffixes:
            tid = (os.environ.get(f'TELEGRAM_ID{sfx}') or '').strip()
            if tid:
                configured.append((sfx, tid))

        if not configured:
            # どの TELEGRAM_ID も未設定 → スキップ
            return 'skip'

        # 送信者IDと一致するsuffixを探す
        sender = str(telegram_user_id) if telegram_user_id is not None else ''
        matched_suffix: Optional[str] = None
        for sfx, tid in configured:
            if sender == tid:
                matched_suffix = sfx
                break

        if matched_suffix is None:
            return 'unauthorized'

        # 見つかったsuffixの値をベース名に適用
        for k in keys:
            val = os.environ.get(f'{k}{matched_suffix}')
            if val is not None:
                os.environ[k] = val
        return 'ok'
    except Exception as e:
        logger.warning(f"Failed to apply env variant: {e}")
        return 'unauthorized'


def send_telegram_message(chat_id: Optional[int], text: str) -> None:
    if chat_id is None:
        return
    tg_send_message(chat_id, text)


def verify_telegram_secret(request):
    """
    TelegramのWebhookシークレットヘッダーを検証する。
    setWebhook時に指定した secret_token は、配信時に
    ヘッダー 'X-Telegram-Bot-Api-Secret-Token' として送られてくる。
    """
    try:
        expected_secret = os.environ.get('WEBHOOK_API_KEY')
        if not expected_secret:
            logger.error('WEBHOOK_API_KEY environment variable not set')
            return False

        provided_secret = request.headers.get('X-Telegram-Bot-Api-Secret-Token')
        if not provided_secret:
            logger.warning('Missing X-Telegram-Bot-Api-Secret-Token header')
            return False

        import hmac
        if not hmac.compare_digest(expected_secret, provided_secret):
            logger.warning('Invalid Telegram secret token')
            return False

        return True
    except Exception as e:
        logger.error(f'Error verifying telegram secret: {str(e)}')
        return False


def telegram_webhook(request):
    """
    Google Cloud Functionsのエントリーポイント
    Telegram Bot APIからのWebhookを受け取り、画像処理とObsidianへの追記を行う
    """
    try:
        # リクエストの検証
        if request.method != 'POST':
            return {'error': 'Method not allowed'}, 405
        
        # Telegram secret認証
        if not verify_telegram_secret(request):
            logger.warning("Unauthorized access attempt")
            return {'error': 'Unauthorized'}, 401
        
        # JSONペイロードの解析
        payload = request.get_json()
        if not payload:
            logger.error("Empty payload received")
            return {'error': 'Empty payload'}, 400
        
        logger.info(f"Received payload: {json.dumps(payload, indent=2)}")
        
        # メッセージ基本情報
        message = payload.get('message', {}) or {}
        chat = message.get('chat', {}) or {}
        chat_id = chat.get('id')
        from_user = message.get('from', {}) or {}
        from_user_id = from_user.get('id', chat_id)

        # 送信者IDに対応する環境変数セットを適用
        variant_result = _apply_env_variant_for_sender(from_user_id)
        if variant_result == 'skip':
            logger.info('No TELEGRAM_ID configured; skipping processing.')
            return {'status': 'skipped: no TELEGRAM_ID configured'}, 200
        if variant_result == 'unauthorized':
            logger.info('Message from non-target Telegram ID; ignoring.')
            if chat_id is not None:
                send_telegram_message(chat_id, '対象ID以外からのメッセージです。')
            return {'status': 'ignored: unauthorized sender'}, 200

        # メッセージから画像ファイルIDを取得
        file_id = tg_extract_image_file_id(payload)
        if not file_id:
            # 画像がない場合はテキストメモの追記を試みる
            text_message = message.get('text', '') or ''
            if text_message.strip():
                logger.info("No image found. Appending text memo to the daily note.")
                # コードブロック（````memo_HHMM.YYYY-MM-DD 形式）をここで生成
                timestamp_block = datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%H%M.%Y-%m-%d')
                code_block = f"````memo_{timestamp_block}\n{text_message}\n````\n"
                memo_ok = note_append_text_memo(code_block)
                if memo_ok:
                    if chat_id is not None:
                        now = datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y-%m-%d %H:%M')
                        send_telegram_message(chat_id, f"メモを追記しました（{now}）")
                    return {'status': 'memo appended'}, 200
                else:
                    logger.error("Failed to append memo to Obsidian note")
                    if chat_id is not None:
                        send_telegram_message(chat_id, "メモの追記に失敗しました。")
                    return {'error': 'Failed to append memo to note'}, 500
            else:
                logger.info("No image or text found in message")
                if chat_id is not None:
                    send_telegram_message(chat_id, "内容が空です。テキストまたは画像を送ってください。")
                return {'status': 'No content'}, 200
        
        # 画像のダウンロード
        image_data = tg_download_image(file_id)
        if not image_data:
            logger.error("Failed to download image")
            if chat_id is not None:
                send_telegram_message(chat_id, "画像のダウンロードに失敗しました。もう一度お試しください。")
            return {'error': 'Failed to download image'}, 500
        
        # 画像の処理（圧縮とAVIF変換）- 5回まで再試行
        processed_image_path = None
        max_retries = 5
        for attempt in range(max_retries):
            logger.info(f"Image processing attempt {attempt + 1}/{max_retries}")
            processed_image_path = process_image_to_temp(image_data)
            if processed_image_path:
                break
            if attempt < max_retries - 1:
                import time
                time.sleep(1)
        
        if not processed_image_path:
            logger.error(f"Failed to process image after {max_retries} attempts")
            if chat_id is not None:
                send_telegram_message(chat_id, f"画像の処理に失敗しました（{max_retries}回試行）。しばらくしてからお試しください。")
            return {'error': 'Failed to process image after retries'}, 500
        
        # Obsidianの特定フォルダに画像を保存
        obsidian_image_path = local_save_image(processed_image_path)
        if not obsidian_image_path:
            logger.error("Failed to save image to Obsidian")
            if chat_id is not None:
                send_telegram_message(chat_id, "Obsidianへの保存に失敗しました。")
            return {'error': 'Failed to save image to Obsidian'}, 500
        
        # WebDAVサーバーへのアップロード（バックアップ用）
        uploaded_url = upload_to_webdav(processed_image_path)
        if not uploaded_url:
            logger.warning("Failed to upload to WebDAV, but continuing with local image")
        
        # Obsidianデイリーノートへの追記（ローカル画像パスを使用）
        success = note_append_image_link(obsidian_image_path)
        if not success:
            logger.error("Failed to append to Obsidian note")
            if chat_id is not None:
                send_telegram_message(chat_id, "デイリーノートへの追記に失敗しました。")
            return {'error': 'Failed to append to Obsidian note'}, 500
        
        # 一時ファイルのクリーンアップ
        cleanup_temp_file(processed_image_path)
        
        logger.info("Image processing and note update completed successfully")
        if chat_id is not None:
            now = datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y-%m-%d %H:%M')
            success_msg = f"保存しました（{now}）\n- ノートに追記済み\n- 画像: {obsidian_image_path}"
            if uploaded_url:
                success_msg += f"\n- バックアップURL: {uploaded_url}"
            send_telegram_message(chat_id, success_msg)
        return {'status': 'success', 'image_url': uploaded_url}, 200
        
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return {'error': 'Internal server error'}, 500


def extract_image_file_id(payload: Dict[str, Any]) -> Optional[str]:
    """
    Telegramのメッセージペイロードから画像ファイルIDを抽出する
    """
    try:
        message = payload.get('message', {})
        if not message:
            return None
        
        # 写真（photo）の配列をチェック
        photos = message.get('photo', [])
        if photos:
            # 最高解像度の写真を選択（最後の要素が通常最高解像度）
            return photos[-1].get('file_id')
        
        # ドキュメント（document）をチェック
        document = message.get('document', {})
        if document:
            mime_type = document.get('mime_type', '')
            if mime_type.startswith('image/'):
                return document.get('file_id')
        
        return None
        
    except Exception as e:
        logger.error(f"Error extracting file ID: {str(e)}")
        return None


def download_telegram_image(file_id: str) -> Optional[bytes]:
    """
    Telegram Bot APIを使用して画像ファイルをダウンロードする
    """
    try:
        bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
        if not bot_token:
            logger.error("TELEGRAM_BOT_TOKEN environment variable not set")
            return None
        
        # ファイル情報を取得
        file_info_url = f"https://api.telegram.org/bot{bot_token}/getFile"
        file_info_response = requests.get(file_info_url, params={'file_id': file_id})
        file_info_response.raise_for_status()
        
        file_info = file_info_response.json()
        if not file_info.get('ok'):
            logger.error(f"Failed to get file info: {file_info}")
            return None
        
        file_path = file_info['result']['file_path']
        
        # ファイルをダウンロード
        file_url = f"https://api.telegram.org/file/bot{bot_token}/{file_path}"
        file_response = requests.get(file_url)
        file_response.raise_for_status()
        
        logger.info(f"Successfully downloaded image: {file_path}")
        return file_response.content
        
    except Exception as e:
        logger.error(f"Error downloading image: {str(e)}")
        return None


def process_image(image_data: bytes) -> Optional[str]:
    """
    画像を圧縮し、AVIF形式に変換する（失敗時はWebPにフォールバック）
    複数のAVIF変換方法を試行して成功率を最大化
    """
    try:
        # 画像を開く
        with Image.open(io.BytesIO(image_data)) as img:
            # RGBモードに変換
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # 画像サイズを最適化（最大1920px幅）
            max_width = int(os.environ.get('MAX_IMAGE_WIDTH', 1920))
            if img.width > max_width:
                ratio = max_width / img.width
                new_height = int(img.height * ratio)
                img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
            
            # 方法1: pillow-heifを使用したAVIF変換（再試行付き）
            if HEIF_AVAILABLE:
                for attempt in range(3):  # 3回まで再試行
                    try:
                        with tempfile.NamedTemporaryFile(suffix='.avif', delete=False) as temp_file:
                            temp_path = temp_file.name
                        
                        # register_heif_opener()により、PILの標準save()でAVIFが可能
                        img.save(temp_path, format='AVIF', quality=85, optimize=True)
                        logger.info(f"Image processed as AVIF (pillow-heif, attempt {attempt + 1}) and saved to: {temp_path}")
                        return temp_path
                    except Exception as e:
                        logger.warning(f"AVIF conversion with pillow-heif failed (attempt {attempt + 1}): {e}")
                        if attempt < 2:  # 最後の試行でない場合
                            import time
                            time.sleep(0.5)  # 0.5秒待機
            
            # 方法2: pillow-avif-pluginを使用したAVIF変換（再試行付き）
            if AVIF_PLUGIN_AVAILABLE:
                for attempt in range(3):  # 3回まで再試行
                    try:
                        with tempfile.NamedTemporaryFile(suffix='.avif', delete=False) as temp_file:
                            temp_path = temp_file.name
                        
                        # pillow-avif-pluginを使用
                        img.save(temp_path, format='AVIF', quality=85, optimize=True)
                        logger.info(f"Image processed as AVIF (pillow-avif-plugin, attempt {attempt + 1}) and saved to: {temp_path}")
                        return temp_path
                    except Exception as e:
                        logger.warning(f"AVIF conversion with pillow-avif-plugin failed (attempt {attempt + 1}): {e}")
                        if attempt < 2:  # 最後の試行でない場合
                            import time
                            time.sleep(0.5)  # 0.5秒待機
            
            # 方法3: WebP形式で保存（フォールバック）
            with tempfile.NamedTemporaryFile(suffix='.webp', delete=False) as temp_file:
                temp_path = temp_file.name
            
            img.save(temp_path, format='WebP', quality=85, optimize=True)
            logger.info(f"Image processed as WebP (fallback) and saved to: {temp_path}")
            return temp_path
        
    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        return None


def save_image_to_obsidian(file_path: str) -> Optional[str]:
    """
    処理された画像をObsidianの特定フォルダに保存する
    """
    try:
        # 環境変数からパスを取得
        obsidian_base_path = os.environ.get('OBSIDIAN_DAILY_NOTE_PATH')
        image_folder = os.environ.get('OBSIDIAN_IMAGE_FOLDER', 'Images')
        
        if not obsidian_base_path:
            logger.error("OBSIDIAN_DAILY_NOTE_PATH environment variable not set")
            return None
        
        # 画像フォルダのパスを構築
        image_folder_path = os.path.join(obsidian_base_path, image_folder)
        
        # 画像フォルダが存在しない場合は作成
        os.makedirs(image_folder_path, exist_ok=True)
        
        # ファイル名を生成（タイムスタンプ付き, JST）
        timestamp = datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y%m%d_%H%M%S')
        # ファイル拡張子を動的に取得
        file_ext = os.path.splitext(file_path)[1]
        filename = f"DP_{timestamp}{file_ext}"
        local_image_path = os.path.join(image_folder_path, filename)
        
        # ファイルをコピー
        import shutil
        shutil.copy2(file_path, local_image_path)
        
        # 相対パスを返す（Obsidianの内部リンク用）
        relative_path = os.path.join(image_folder, filename)
        
        logger.info(f"Image saved to Obsidian: {local_image_path}")
        return relative_path
        
    except Exception as e:
        logger.error(f"Error saving image to Obsidian: {str(e)}")
        return None


def upload_to_webdav(file_path: str) -> Optional[str]:
    """
    処理された画像をWebDAVサーバー（Infinicloud）にアップロードする
    """
    try:
        webdav_url = os.environ.get('WEBDAV_URL')
        webdav_username = os.environ.get('WEBDAV_USERNAME')
        webdav_password = os.environ.get('WEBDAV_PASSWORD')
        # WebDAV上の保存先は Obsidian のフォルダと画像フォルダを合成
        def _clean_env_path(value: Optional[str]) -> str:
            if not value:
                return ''
            # 前後の空白と引用符を除去
            cleaned = value.strip().strip('"').strip("'")
            return cleaned

        obsidian_daily_note_path = _clean_env_path(os.environ.get('OBSIDIAN_DAILY_NOTE_PATH'))
        obsidian_image_folder = _clean_env_path(os.environ.get('OBSIDIAN_IMAGE_FOLDER'))
        
        if not all([webdav_url, webdav_username, webdav_password]):
            logger.error("WebDAV credentials not properly configured")
            return None
        
        # WebDAV接続を確立
        options = {
            'webdav_hostname': webdav_url,
            'webdav_login': webdav_username,
            'webdav_password': webdav_password,
        }
        webdav = Client(options)
        
        # ファイル名を生成（タイムスタンプ付き）
        timestamp = datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y%m%d_%H%M%S')
        # ファイル拡張子を動的に取得
        file_ext = os.path.splitext(file_path)[1]
        filename = f"DP_{timestamp}{file_ext}"
        # リモートディレクトリを Obsidian 設定から構築
        remote_parts = []
        if obsidian_daily_note_path:
            # 例: "🔒️Private/📅Daily Note/" → "🔒️Private/📅Daily Note"
            clean = obsidian_daily_note_path.replace('\\', '/').strip('/')
            if clean:
                remote_parts.append(clean)
        if obsidian_image_folder:
            # 例: "DailyPhotos/" → "DailyPhotos"
            img_clean = obsidian_image_folder.replace('\\', '/').strip('/')
            if img_clean:
                remote_parts.append(img_clean)

        if remote_parts:
            remote_dir_clean = '/'.join(remote_parts)
            remote_path = f"/{remote_dir_clean}/{filename}"
        else:
            remote_path = f"/{filename}"
        
        # ディレクトリを作成（存在しない場合）
        try:
            parent_dir = '/'.join(remote_path.split('/')[:-1]) or '/'
            if parent_dir and parent_dir != '/':
                # ネストしたディレクトリを順に作成
                parts = parent_dir.strip('/').split('/')
                cur = ''
                for p in parts:
                    cur += '/' + p
                    if not webdav.check(cur):
                        webdav.mkdir(cur)
        except Exception as e:
            logger.warning(f"Failed to ensure remote directory exists: {str(e)}")

        # ファイルをアップロード
        webdav.upload_sync(remote_path=remote_path, local_path=file_path)

        # アップロード結果を確認
        if not webdav.check(remote_path):
            logger.error(f"WebDAV upload verification failed for: {remote_path}")
            return None
        
        # アップロードされたファイルのURLを生成
        uploaded_url = f"{webdav_url.rstrip('/')}{remote_path}"
        
        logger.info(f"Image uploaded to WebDAV: {uploaded_url}")
        return uploaded_url
        
    except Exception as e:
        logger.error(f"Error uploading to WebDAV: {str(e)}")
        return None


def append_to_obsidian_note(image_path: str) -> bool:
    """
    Obsidianデイリーノートに画像リンクを追記する
    """
    try:
        # 環境変数からフォルダパスとファイル名形式を取得（引用符除去）
        def _clean(s: Optional[str]) -> str:
            return (s or '').strip().strip('"').strip("'")

        folder_path = _clean(os.environ.get('OBSIDIAN_DAILY_NOTE_PATH'))
        filename_format = _clean(os.environ.get('OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT'))
        raw_section_heading = os.environ.get('OBSIDIAN_SECTION_HEADING', '## Telegramからの画像')
        section_heading = _clean(raw_section_heading)
        
        if not folder_path:
            logger.error("OBSIDIAN_DAILY_NOTE_PATH environment variable not set")
            return False
        
        if not filename_format:
            logger.error("OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT environment variable not set")
            return False
        
        # 現在の日時でファイル名を動的生成
        now = datetime.now(ZoneInfo('Asia/Tokyo'))
        weekday_jp = ['月', '火', '水', '木', '金', '土', '日'][now.weekday()]
        
        # ファイル名を生成
        filename = filename_format.format(
            year=now.year,
            month=now.month,
            day=now.day,
            weekday=weekday_jp
        )
        
        # WebDAVクライアント初期化
        webdav_url = os.environ.get('WEBDAV_URL')
        webdav_username = os.environ.get('WEBDAV_USERNAME')
        webdav_password = os.environ.get('WEBDAV_PASSWORD')
        if not all([webdav_url, webdav_username, webdav_password]):
            logger.error('WebDAV credentials not properly configured for note append')
            return False

        webdav = Client({
            'webdav_hostname': webdav_url,
            'webdav_login': webdav_username,
            'webdav_password': webdav_password,
        })

        # リモートのノートパスを構築（フォルダ + ファイル名.md）
        remote_note_dir = folder_path.replace('\\', '/').strip('/')
        remote_note_path = f"/{remote_note_dir}/{filename}.md" if remote_note_dir else f"/{filename}.md"

        # 現在の日時で内部リンク（Obsidian形式）を生成
        # 例: ![[DailyPhotos/DP_....avif]]
        link_text = f"![[{image_path}]]"
        logger.info(f"Appending internal link: {link_text}")

        # リモートの既存ノートを取得
        content = ''
        try:
            logger.info(f"Checking remote note exists: {remote_note_path}")
            if webdav.check(remote_note_path):
                with tempfile.NamedTemporaryFile(delete=False) as tmpdl:
                    tmp_local = tmpdl.name
                webdav.download_sync(remote_path=remote_note_path, local_path=tmp_local)
                with open(tmp_local, 'r', encoding='utf-8') as f:
                    content = f.read()
                os.unlink(tmp_local)
                logger.info("Downloaded existing note content")
            else:
                content = f"# {now.strftime('%Y年%m月%d日')} ({weekday_jp}曜日)\n\n"
                logger.info("Note not found, creating new note content")
        except Exception as e:
            logger.warning(f"Failed to download existing note: {str(e)}. Creating new content.")
            content = f"# {now.strftime('%Y年%m月%d日')} ({weekday_jp}曜日)\n\n"
        
        # 既存の行は一切変更せず、末尾にのみ追記（見出しが無ければ見出しも末尾に追記）
        trailing = ""
        if section_heading not in content:
            trailing += f"\n\n{section_heading}\n"
        trailing += f"\n{link_text}\n"
        content = content.rstrip() + trailing
        
        # 変更内容を一時ファイルに保存してアップロード
        with tempfile.NamedTemporaryFile('w', delete=False, encoding='utf-8') as tmpup:
            tmpup.write(content)
            upload_local = tmpup.name
        # ノートディレクトリを作成（なければ）
        try:
            parent_dir = '/'.join(remote_note_path.split('/')[:-1]) or '/'
            if parent_dir and parent_dir != '/':
                parts = parent_dir.strip('/').split('/')
                cur = ''
                for p in parts:
                    cur += '/' + p
                    if not webdav.check(cur):
                        webdav.mkdir(cur)
        except Exception as e:
            logger.warning(f"Failed to ensure note directory exists: {str(e)}")

        webdav.upload_sync(remote_path=remote_note_path, local_path=upload_local)
        logger.info(f"Uploaded updated note to: {remote_note_path}")
        os.unlink(upload_local)
        
        logger.info(f"Successfully appended image link to Obsidian note: {remote_note_path}")
        return True
        
    except Exception as e:
        logger.error(f"Error appending to Obsidian note: {str(e)}")
        return False


def append_text_memo_to_obsidian_note(text_message: str) -> bool:
    """
    Obsidianデイリーノートにテキストをコードブロック（memo）として追記する
    フォーマット:
    ````memo YYYY-MM-DD hh:mm:ss
    [メモ内容]
    ````
    """
    try:
        def _clean(s: Optional[str]) -> str:
            return (s or '').strip().strip('"').strip("'")

        folder_path = _clean(os.environ.get('OBSIDIAN_DAILY_NOTE_PATH'))
        filename_format = _clean(os.environ.get('OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT'))
        raw_section_heading = os.environ.get('OBSIDIAN_SECTION_HEADING', '## Telegramからの画像')
        section_heading = _clean(raw_section_heading)

        if not folder_path or not filename_format:
            logger.error("Daily note path or filename format not set")
            return False

        now = datetime.now(ZoneInfo('Asia/Tokyo'))
        # コードブロックの見出しを memo_hhmm.YYYY-MM-DD に変更
        timestamp_block = now.strftime('%H%M.%Y-%m-%d')
        weekday_jp = ['月', '火', '水', '木', '金', '土', '日'][now.weekday()]
        filename = filename_format.format(year=now.year, month=now.month, day=now.day, weekday=weekday_jp)

        webdav_url = os.environ.get('WEBDAV_URL')
        webdav_username = os.environ.get('WEBDAV_USERNAME')
        webdav_password = os.environ.get('WEBDAV_PASSWORD')
        if not all([webdav_url, webdav_username, webdav_password]):
            logger.error('WebDAV credentials not properly configured for memo append')
            return False

        webdav = Client({'webdav_hostname': webdav_url, 'webdav_login': webdav_username, 'webdav_password': webdav_password})

        remote_note_dir = folder_path.replace('\\', '/').strip('/')
        remote_note_path = f"/{remote_note_dir}/{filename}.md" if remote_note_dir else f"/{filename}.md"

        # 既存のノートを取得
        content = ''
        if webdav.check(remote_note_path):
            with tempfile.NamedTemporaryFile(delete=False) as tmpdl:
                tmp_local = tmpdl.name
            webdav.download_sync(remote_path=remote_note_path, local_path=tmp_local)
            with open(tmp_local, 'r', encoding='utf-8') as f:
                content = f.read()
            os.unlink(tmp_local)
        else:
            content = f"# {now.strftime('%Y年%m月%d日')} ({weekday_jp}曜日)\n\n"

        # コードブロックを作成（````memo_hhmm.YYYY-MM-DD 形式）
        code_block = f"````memo_{timestamp_block}\n{text_message}\n````\n"

        # 既存の行は変更せず、末尾にのみ追記（見出しが無ければ見出しも末尾に追記）
        trailing = ""
        if section_heading not in content:
            trailing += f"\n\n{section_heading}\n"
        trailing += f"\n{code_block}"
        content = content.rstrip() + trailing

        # アップロード
        with tempfile.NamedTemporaryFile('w', delete=False, encoding='utf-8') as tmpup:
            tmpup.write(content)
            upload_local = tmpup.name

        # ディレクトリ作成
        parent_dir = '/'.join(remote_note_path.split('/')[:-1]) or '/'
        if parent_dir and parent_dir != '/':
            parts = parent_dir.strip('/').split('/')
            cur = ''
            for p in parts:
                cur += '/' + p
                if not webdav.check(cur):
                    webdav.mkdir(cur)

        webdav.upload_sync(remote_path=remote_note_path, local_path=upload_local)
        os.unlink(upload_local)
        logger.info(f"Appended memo code block to: {remote_note_path}")
        return True
    except Exception as e:
        logger.error(f"Error appending memo to note: {str(e)}")
        return False

def cleanup_temp_file(file_path: str) -> None:
    """
    一時ファイルをクリーンアップする
    """
    try:
        if os.path.exists(file_path):
            os.unlink(file_path)
            logger.info(f"Cleaned up temporary file: {file_path}")
    except Exception as e:
        logger.error(f"Error cleaning up temporary file: {str(e)}")


# 必要なimportを追加
import io
