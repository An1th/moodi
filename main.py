#!/usr/bin/env python3
"""Launch MOODI; --data-dir allows isolated testing without touching your journal."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time


STARTUP_DELAY_SECONDS = 5 * 60


def install_autostart():
    """Register MOODI for the current user's graphical desktop session."""
    script = str(Path(__file__).resolve())
    if sys.platform == 'win32':
        pythonw = Path(sys.executable).with_name('pythonw.exe')
        if not pythonw.is_file():
            raise OSError(f'Could not find {pythonw}')
        env = {
            **os.environ,
            'MOODI_STARTUP_TARGET': str(pythonw),
            'MOODI_STARTUP_ARGS': subprocess.list2cmdline([script, '--autostart']),
            'MOODI_STARTUP_DIRECTORY': str(Path(script).parent),
        }
        command = """
            $ErrorActionPreference = 'Stop'
            $startup = [Environment]::GetFolderPath('Startup')
            $shell = New-Object -ComObject WScript.Shell
            $shortcut = $shell.CreateShortcut((Join-Path $startup 'MOODI.lnk'))
            $shortcut.TargetPath = $env:MOODI_STARTUP_TARGET
            $shortcut.Arguments = $env:MOODI_STARTUP_ARGS
            $shortcut.WorkingDirectory = $env:MOODI_STARTUP_DIRECTORY
            $shortcut.Save()
        """
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        result = subprocess.run(
            [str(powershell), '-NoProfile', '-NonInteractive', '-Command', command],
            env=env, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise OSError(result.stderr.strip() or 'Could not create the Windows Startup shortcut.')
    elif sys.platform.startswith('linux'):
        config_home = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
        directory = config_home / 'autostart'
        directory.mkdir(parents=True, exist_ok=True)

        def desktop_arg(value):
            quoted = ''.join('\\' + char if char in '\\"$`' else char for char in value)
            return '"' + quoted.replace('\\', '\\\\').replace('%', '%%').replace('\n', '\\n').replace('\r', '\\r') + '"'

        command = ' '.join(desktop_arg(arg) for arg in (sys.executable, script, '--autostart'))
        entry = '[Desktop Entry]\nType=Application\nName=MOODI\nExec=' + command + '\nTerminal=false\n'
        (directory / 'moodi.desktop').write_text(entry, encoding='utf-8')
    else:
        raise OSError('Automatic startup is supported on Windows and Linux.')


def lock_instance(handle, wait_seconds=0):
    """Keep one running process per journal directory.

    After an update the new MOODI waits up to `wait_seconds` for the old one to close."""
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            if sys.platform == 'win32':
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)


def main():
    parser=argparse.ArgumentParser(description='MOODI desktop mood companion')
    parser.add_argument('--data-dir',type=Path,help='Optional custom journal directory')
    parser.add_argument('--no-prompt',action='store_true',help='Open companion without the initial speech bubble')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--install-autostart', action='store_true', help='Register startup at desktop sign-in')
    mode.add_argument('--autostart', action='store_true', help='Wait five minutes before launching')
    parser.add_argument('--after-update', action='store_true', help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.install_autostart:
        try:
            install_autostart()
        except OSError as error:
            print(f'Could not register MOODI for startup: {error}', file=sys.stderr)
            return 1
        print('MOODI is registered to start five minutes after desktop sign-in.')
        return 0
    if args.autostart:
        time.sleep(STARTUP_DELAY_SECONDS)

    from moodi.core import data_directory
    folder = args.data_dir if args.data_dir is not None else data_directory()
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        handle = (folder / 'instance.lock').open('a+b')
    except OSError as error:
        print(f'Could not access the MOODI journal folder: {error}', file=sys.stderr)
        return 1
    with handle:
        try:
            lock_instance(handle, wait_seconds=30 if args.after_update else 0)
        except BlockingIOError:
            print('MOODI is already running for this journal.')
            return 0
        except OSError as error:
            # Windows reports a competing byte-range lock as EACCES.
            import errno
            if sys.platform == 'win32' and error.errno == errno.EACCES:
                print('MOODI is already running for this journal.')
                return 0
            raise
        return run_desktop(args)


def run_desktop(args):
    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        print('MOODI needs Python with Tkinter. See README.md for Linux and Windows setup.',file=sys.stderr)
        return 1
    from moodi.core import Store
    from moodi.app import App
    try:
        root=tk.Tk()
    except tk.TclError as error:
        print(f'Could not open a desktop window: {error}\nRun MOODI in your graphical desktop session.',file=sys.stderr)
        return 1
    try:
        store=Store(args.data_dir)
        app=App(root,store,start_prompt=not args.no_prompt)
    except Exception as error:
        messagebox.showerror('MOODI could not start',f'{error}\n\nNo journal was deleted. Check your data-folder permissions.',parent=root)
        root.destroy()
        return 1
    from moodi import __version__
    print(f'MOODI {__version__} started · Python {sys.version.split()[0]} · Tk {tk.TkVersion} · '
          f'character transparency: {app.companion.shape.mode} · font: {__import__("moodi.app").app.FONT}',flush=True)
    from moodi.app import FONT, TYPEWRITER
    if any(word in FONT.lower() for word in TYPEWRITER):
        print('Note: this Python\'s Tk offers only typewriter-style fonts. Set MOODI_FONT to a font name, '
              'or run MOODI with your system Python (python3 with the python3-tk package).',flush=True)
    root.mainloop()
    return 0


if __name__=='__main__':
    raise SystemExit(main())
