from typing import Optional

from .config import daily_note_filename, daily_note_paths, now_jst
from .webdav import get_client, download_text, upload_text


def build_remote_note_path() -> Optional[str]:
    folder_path, filename_format, _ = daily_note_paths()
    if not folder_path or not filename_format:
        return None
    filename = daily_note_filename(filename_format)
    remote_note_dir = folder_path.replace('\\', '/').strip('/')
    return f"/{remote_note_dir}/{filename}.md" if remote_note_dir else f"/{filename}.md"


def append_image_link(image_path: str) -> bool:
    client = get_client()
    if client is None:
        return False
    remote_path = build_remote_note_path()
    if remote_path is None:
        return False

    folder_path, _, section_heading = daily_note_paths()
    now = now_jst()
    weekday = ['月', '火', '水', '木', '金', '土', '日'][now.weekday()]
    header = f"# {now.strftime('%Y年%m月%d日')} ({weekday}曜日)\n\n"

    content = download_text(client, remote_path) or header

    link_text = f"![[{image_path}]]"
    trailing = ""
    if section_heading not in content:
        trailing += f"\n\n{section_heading}\n"
    trailing += f"\n{link_text}\n"
    content = content.rstrip() + trailing

    upload_text(client, remote_path, content)
    return True


def append_text_memo(code_block: str) -> bool:
    client = get_client()
    if client is None:
        return False
    remote_path = build_remote_note_path()
    if remote_path is None:
        return False

    _, _, section_heading = daily_note_paths()
    now = now_jst()
    weekday = ['月', '火', '水', '木', '金', '土', '日'][now.weekday()]
    header = f"# {now.strftime('%Y年%m月%d日')} ({weekday}曜日)\n\n"

    content = download_text(client, remote_path) or header

    trailing = ""
    if section_heading not in content:
        trailing += f"\n\n{section_heading}\n"
    trailing += f"\n{code_block}"
    content = content.rstrip() + trailing

    upload_text(client, remote_path, content)
    return True



