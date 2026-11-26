"""Updates: MOODI checks GitHub for a newer version and installs it when you press the button.

The journal is never touched by an update. Before anything changes, MOODI copies
the journal into a backups folder next to it, and keeps the old program files in
.update-backup/<old version>/ inside the MOODI folder. Only the program files that
come in the download are replaced; your .venv and anything else in the folder stay.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from . import __version__

REPO = 'An1th/moodi'
BRANCH = 'main'
RAW = f'https://raw.githubusercontent.com/{REPO}/{BRANCH}/'
ZIP = f'https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}'
CHECK_HOURS = 6
APP_FOLDER = Path(__file__).resolve().parents[1]
KEEP = {'.venv', 'venv', '.git', '.update-backup', '__pycache__'}   # never replaced or removed
STATE_FILE = 'updates.json'


class UpdateError(Exception):
    """A message the person can read."""


def parse_version(text):
    match = re.search(r"__version__\s*=\s*['\"]([0-9]+(?:\.[0-9]+)*)['\"]", text or '')
    return match.group(1) if match else None


def version_tuple(version):
    return tuple(int(part) for part in str(version).split('.') if part.isdigit())


def newer(remote, local=__version__):
    return bool(remote) and version_tuple(remote) > version_tuple(local)


def fetch(url, timeout=20):
    request = urllib.request.Request(url, headers={'User-Agent': 'MOODI-desktop', 'Cache-Control': 'no-cache'})
    from .friends import ssl_context
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=ssl_context()) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise UpdateError('MOODI could not find its updates on GitHub.') from error
        raise UpdateError(f'GitHub answered with an error ({error.code}).') from error
    except (urllib.error.URLError, OSError) as error:
        raise UpdateError('MOODI could not reach GitHub. Check your internet connection.') from error


def summary(notes, limit=220):
    """The first lines of a release note, as one short paragraph for the bubble."""
    lines = []
    for line in (notes or '').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            if lines and not line:
                break
            continue
        lines.append(line.lstrip('-* ').replace('**', '').replace('`', ''))
    text = ' '.join(lines)
    return text if len(text) <= limit else text[:limit - 1].rsplit(' ', 1)[0] + '…'


def check(fetch=None):
    """Returns {'version', 'notes'} when GitHub has a newer MOODI, else None."""
    fetch = fetch or globals()['fetch']
    remote = parse_version(fetch(RAW + 'moodi/__init__.py').decode('utf-8', 'replace'))
    if not newer(remote):
        return None
    try:
        notes = fetch(RAW + f'docs/RELEASE-{remote}.md').decode('utf-8', 'replace')
    except UpdateError:
        notes = ''
    return {'version': remote, 'notes': summary(notes)}


# ---- small state file next to the journal ----
def load_state(folder):
    try:
        data = json.loads((Path(folder) / STATE_FILE).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(folder, state):
    path = Path(folder) / STATE_FILE
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, indent=2), encoding='utf-8')
    os.replace(temporary, path)


# ---- installing ----
def backup_journal(db, folder, version):
    """Copy the open journal safely (SQLite's own backup) into <journal folder>/backups/."""
    target_dir = Path(folder) / 'backups'
    target_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime('%Y-%m-%d-%H%M')
    target = target_dir / f'journal-{stamp}-before-{version}.sqlite3'
    copy = sqlite3.connect(target)
    try:
        db.backup(copy)
    finally:
        copy.close()
    if os.name != 'nt':
        target.chmod(0o600)
    return target


def unpack(data, expected):
    """Read the downloaded zip: {relative path: bytes}, checked to be a MOODI of `expected` version."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise UpdateError('The download was damaged. Please try again.') from error
    files = {}
    for info in archive.infolist():
        if info.is_dir():
            continue
        parts = info.filename.split('/')[1:]             # drop "moodi-main/"
        if not parts or any(part in ('', '.', '..') for part in parts) or parts[0] in KEEP:
            continue
        files['/'.join(parts)] = archive.read(info)
    if 'main.py' not in files or 'moodi/__init__.py' not in files:
        raise UpdateError('The download does not look like MOODI. Nothing was changed.')
    if parse_version(files['moodi/__init__.py'].decode('utf-8', 'replace')) != expected:
        raise UpdateError('GitHub changed while MOODI was downloading. Please try again.')
    return files


def install(files, app_folder=None, old_version=__version__):
    """Write the new files into the MOODI folder, keeping the old ones in .update-backup."""
    app_folder = Path(app_folder or APP_FOLDER)
    keep = app_folder / '.update-backup' / old_version
    written = []
    try:
        for relative, content in files.items():
            target = app_folder / relative
            if target.is_file():
                if target.read_bytes() == content:
                    continue
                saved = keep / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, saved)
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.moodi-new')
            temporary.write_bytes(content)
            if target.is_file():
                shutil.copymode(target, temporary)
            elif relative.endswith('.sh'):
                temporary.chmod(0o755)
            os.replace(temporary, target)
            written.append(relative)
    except OSError as error:
        # Put back what was already replaced, so MOODI is never left half-updated.
        for relative in written:
            saved = keep / relative
            if saved.is_file():
                shutil.copy2(saved, app_folder / relative)
            else:
                try:
                    (app_folder / relative).unlink()
                except OSError:
                    pass
        raise UpdateError(f'MOODI could not write its files ({error}). Nothing was changed.') from error
    return written


def install_requirements(app_folder=None, python=None):
    """Install new Python packages if requirements.txt changed. Never fatal: MOODI runs without Pillow."""
    requirements = Path(app_folder or APP_FOLDER) / 'requirements.txt'
    if not requirements.is_file():
        return True
    python = python or sys.executable
    if Path(python).name.lower() == 'pythonw.exe':
        python = str(Path(python).with_name('python.exe'))
    options = {'capture_output': True, 'timeout': 600}
    if sys.platform == 'win32':
        options['creationflags'] = subprocess.CREATE_NO_WINDOW
    try:
        result = subprocess.run([python, '-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r',
                                 str(requirements)], **options)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def update(db, journal_folder, target_version, fetch=None, app_folder=None, requirements=True):
    """Everything the "Update now" button does, apart from restarting.

    With `db` (an open journal connection) the journal is backed up first; that part
    must run on the thread that opened the connection. The app backs up on the Tk
    thread and passes db=None here, from its worker thread."""
    fetch = fetch or globals()['fetch']
    app_folder = Path(app_folder or APP_FOLDER)
    backup = backup_journal(db, journal_folder, __version__) if db is not None else None
    files = unpack(fetch(ZIP, timeout=120), target_version)
    old_requirements = (Path(app_folder) / 'requirements.txt').read_bytes() if (Path(app_folder) / 'requirements.txt').is_file() else b''
    written = install(files, app_folder)
    packages_ok = True
    if requirements and files.get('requirements.txt', b'') != old_requirements:
        packages_ok = install_requirements(app_folder)
    return {'version': target_version, 'backup': str(backup) if backup else None, 'files': len(written),
            'packages_ok': packages_ok}


def restart_command(argv=None, app_folder=None):
    """How to start MOODI again after an update (same Python, same options, no 5-minute wait)."""
    argv = list(sys.argv[1:] if argv is None else argv)
    argv = [arg for arg in argv if arg not in ('--autostart', '--after-update')]
    return [sys.executable, str(Path(app_folder or APP_FOLDER) / 'main.py'), *argv, '--after-update']


def restart(argv=None, app_folder=None):
    app_folder = app_folder or APP_FOLDER
    options = {'cwd': str(app_folder), 'close_fds': True}
    if sys.platform == 'win32':
        options['creationflags'] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options['start_new_session'] = True
    subprocess.Popen(restart_command(argv, app_folder), **options)
