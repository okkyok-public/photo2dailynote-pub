import os
import tempfile
from typing import Optional
from webdav3.client import Client


def get_client() -> Optional[Client]:
    url = os.environ.get('WEBDAV_URL')
    username = os.environ.get('WEBDAV_USERNAME')
    password = os.environ.get('WEBDAV_PASSWORD')
    if not all([url, username, password]):
        return None
    return Client({'webdav_hostname': url, 'webdav_login': username, 'webdav_password': password})


def ensure_dirs(client: Client, remote_path: str) -> None:
    parent = '/'.join(remote_path.split('/')[:-1]) or '/'
    if not parent or parent == '/':
        return
    parts = parent.strip('/').split('/')
    cur = ''
    for p in parts:
        cur += '/' + p
        if not client.check(cur):
            client.mkdir(cur)


def download_text(client: Client, remote_path: str) -> Optional[str]:
    if not client.check(remote_path):
        return None
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp_local = tmp.name
    client.download_sync(remote_path=remote_path, local_path=tmp_local)
    try:
        with open(tmp_local, 'r', encoding='utf-8') as f:
            return f.read()
    finally:
        try:
            os.unlink(tmp_local)
        except Exception:
            pass


def upload_text(client: Client, remote_path: str, content: str) -> None:
    with tempfile.NamedTemporaryFile('w', delete=False, encoding='utf-8') as tmp:
        tmp.write(content)
        tmp_local = tmp.name
    try:
        ensure_dirs(client, remote_path)
        client.upload_sync(remote_path=remote_path, local_path=tmp_local)
    finally:
        try:
            os.unlink(tmp_local)
        except Exception:
            pass



