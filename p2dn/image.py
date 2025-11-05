import io
import os
import shutil
import tempfile
from typing import Optional

from PIL import Image


def process_image_to_temp(image_data: bytes) -> Optional[str]:
    """
    画像をリサイズし、AVIFが利用可能ならAVIF、不可ならWebPで一時ファイルに保存。
    呼び出し元で削除すること。
    """
    try:
        from pillow_heif import register_heif_opener  # type: ignore
        register_heif_opener()
        heif_available = True
    except Exception:
        heif_available = False

    try:
        import pillow_avif  # type: ignore # noqa: F401
        avif_plugin_available = True
    except Exception:
        avif_plugin_available = False

    try:
        with Image.open(io.BytesIO(image_data)) as img:
            if img.mode != 'RGB':
                img = img.convert('RGB')
            max_width = int(os.environ.get('MAX_IMAGE_WIDTH', 1920))
            if img.width > max_width:
                ratio = max_width / img.width
                new_height = int(img.height * ratio)
                img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

            if heif_available:
                for _ in range(3):
                    try:
                        with tempfile.NamedTemporaryFile(suffix='.avif', delete=False) as tmp:
                            path = tmp.name
                        img.save(path, format='AVIF', quality=85, optimize=True)
                        return path
                    except Exception:
                        pass

            if avif_plugin_available:
                for _ in range(3):
                    try:
                        with tempfile.NamedTemporaryFile(suffix='.avif', delete=False) as tmp:
                            path = tmp.name
                        img.save(path, format='AVIF', quality=85, optimize=True)
                        return path
                    except Exception:
                        pass

            with tempfile.NamedTemporaryFile(suffix='.webp', delete=False) as tmp:
                path = tmp.name
            img.save(path, format='WebP', quality=85, optimize=True)
            return path
    except Exception:
        return None


def save_image_to_obsidian(temp_path: str) -> Optional[str]:
    """
    一時ファイルを Obsidian の画像フォルダにコピーし、内部リンク用の相対パスを返す。
    """
    try:
        obsidian_base_path = os.environ.get('OBSIDIAN_DAILY_NOTE_PATH')
        image_folder = os.environ.get('OBSIDIAN_IMAGE_FOLDER', 'Images')
        if not obsidian_base_path:
            return None
        folder_path = os.path.join(obsidian_base_path, image_folder)
        os.makedirs(folder_path, exist_ok=True)
        from datetime import datetime
        from zoneinfo import ZoneInfo
        ts = datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y%m%d_%H%M%S')
        ext = os.path.splitext(temp_path)[1]
        filename = f"DP_{ts}{ext}"
        local_path = os.path.join(folder_path, filename)
        shutil.copy2(temp_path, local_path)
        return os.path.join(image_folder, filename)
    except Exception:
        return None



