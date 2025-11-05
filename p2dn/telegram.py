import io
import json
import os
from typing import Any, Dict, Optional

import requests


def send_message(chat_id: int, text: str) -> None:
    token = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not token:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        requests.post(url, json={'chat_id': chat_id, 'text': text}, timeout=15)
    except Exception:
        pass


def extract_image_file_id(payload: Dict[str, Any]) -> Optional[str]:
    message = payload.get('message', {}) or {}
    photos = message.get('photo', [])
    if photos:
        return photos[-1].get('file_id')
    document = message.get('document', {})
    if document and str(document.get('mime_type', '')).startswith('image/'):
        return document.get('file_id')
    return None


def download_image(file_id: str) -> Optional[bytes]:
    token = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not token:
        return None
    try:
        info_url = f"https://api.telegram.org/bot{token}/getFile"
        resp = requests.get(info_url, params={'file_id': file_id})
        resp.raise_for_status()
        info = resp.json()
        if not info.get('ok'):
            return None
        file_path = info['result']['file_path']
        file_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
        file_resp = requests.get(file_url)
        file_resp.raise_for_status()
        return file_resp.content
    except Exception:
        return None



