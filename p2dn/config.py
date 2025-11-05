import os
from datetime import datetime
from typing import Optional, Tuple
from zoneinfo import ZoneInfo


JST = ZoneInfo('Asia/Tokyo')


def clean_env(value: Optional[str]) -> str:
    """
    環境変数の前後空白と引用符を除去
    """
    return (value or '').strip().strip('"').strip("'")


def now_jst() -> datetime:
    return datetime.now(JST)


def weekday_jp(dt: Optional[datetime] = None) -> str:
    target = dt or now_jst()
    return ['月', '火', '水', '木', '金', '土', '日'][target.weekday()]


def daily_note_filename(fmt: str, dt: Optional[datetime] = None) -> str:
    d = dt or now_jst()
    return fmt.format(year=d.year, month=d.month, day=d.day, weekday=weekday_jp(d))


def daily_note_paths() -> Tuple[str, str, str]:
    """
    OBSIDIAN関連の基本設定を取得して返す。
    戻り値: (folder_path, filename_format, section_heading)
    """
    folder_path = clean_env(os.environ.get('OBSIDIAN_DAILY_NOTE_PATH'))
    filename_format = clean_env(os.environ.get('OBSIDIAN_DAILY_NOTE_FILENAME_FORMAT'))
    section_heading = clean_env(os.environ.get('OBSIDIAN_SECTION_HEADING') or '## Telegramからの画像')
    return folder_path, filename_format, section_heading



