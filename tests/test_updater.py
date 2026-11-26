"""Updates: version checks, the download, installing over the old files, and the journal backup."""
from pathlib import Path
import io
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi import updater, __version__
from moodi.core import Store
from moodi.updater import UpdateError


def bump(version,step=1):
    parts=[int(p) for p in version.split('.')]
    parts[1]+=step
    return '.'.join(map(str,parts))


def make_zip(version,extra=None,top='moodi-main'):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w') as archive:
        archive.writestr(f'{top}/','')
        archive.writestr(f'{top}/main.py','print("new main")\n')
        archive.writestr(f'{top}/moodi/__init__.py',f'"""MOODI desktop companion."""\n__version__ = \'{version}\'\n')
        archive.writestr(f'{top}/moodi/app.py','# new app\n')
        archive.writestr(f'{top}/start-linux.sh','#!/bin/sh\necho new\n')
        archive.writestr(f'{top}/requirements.txt','Pillow>=11,<14\n')
        archive.writestr(f'{top}/.venv/bin/python','not me\n')
        for name,content in (extra or {}).items():archive.writestr(f'{top}/{name}',content)
    return buffer.getvalue()


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app=Path(self.tmp.name)/'moodi-desktop'
        (self.app/'moodi').mkdir(parents=True)
        (self.app/'.venv'/'bin').mkdir(parents=True)
        (self.app/'main.py').write_text('print("old main")\n')
        (self.app/'moodi'/'__init__.py').write_text(f"__version__ = '{__version__}'\n")
        (self.app/'moodi'/'app.py').write_text('# old app\n')
        (self.app/'requirements.txt').write_text('Pillow>=11,<14\n')
        (self.app/'my-notes.txt').write_text('mine\n')
        (self.app/'.venv'/'bin'/'python').write_text('the real venv\n')
        self.journal=Path(self.tmp.name)/'journal'
        self.store=Store(self.journal)
    def tearDown(self):
        self.store.close();self.tmp.cleanup()

    def test_versions(self):
        self.assertEqual(updater.parse_version("__version__ = '0.23.1'\n"),'0.23.1')
        self.assertIsNone(updater.parse_version('nothing here'))
        self.assertTrue(updater.newer('0.23.0','0.22.0'))
        self.assertTrue(updater.newer('0.22.10','0.22.9'))
        self.assertTrue(updater.newer('1.0.0','0.99.9'))
        self.assertFalse(updater.newer('0.22.0','0.22.0'))
        self.assertFalse(updater.newer('0.21.0','0.22.0'))
        self.assertFalse(updater.newer(None,'0.22.0'))

    def test_check_reads_github_and_release_notes(self):
        newer=bump(__version__)
        pages={updater.RAW+'moodi/__init__.py':f"__version__ = '{newer}'\n".encode(),
               updater.RAW+f'docs/RELEASE-{newer}.md':b'# MOODI\n\n## Friends\n\nEvery MOODI can now have a **friend code**,\nso friends can send `hi`.\n\n- more\n'}
        def fetch(url,timeout=20):
            if url not in pages:raise UpdateError('missing')
            return pages[url]
        self.assertEqual(updater.check(fetch),{'version':newer,'notes':'Every MOODI can now have a friend code, so friends can send hi.'})
        pages[updater.RAW+'moodi/__init__.py']=f"__version__ = '{__version__}'\n".encode()
        self.assertIsNone(updater.check(fetch))
        del pages[updater.RAW+f'docs/RELEASE-{newer}.md']
        pages[updater.RAW+'moodi/__init__.py']=f"__version__ = '{newer}'\n".encode()
        self.assertEqual(updater.check(fetch),{'version':newer,'notes':''})
        self.assertTrue(len(updater.summary('word '*200))<=220)

    def test_unpack_checks_the_download(self):
        newer=bump(__version__)
        files=updater.unpack(make_zip(newer,{'../evil.py':'x','docs/RELEASE.md':'notes'}),newer)
        self.assertIn('main.py',files);self.assertIn('docs/RELEASE.md',files)
        self.assertFalse(any(name.startswith('.venv') or '..' in name for name in files))
        with self.assertRaisesRegex(UpdateError,'changed while'):updater.unpack(make_zip(newer),bump(newer))
        with self.assertRaisesRegex(UpdateError,'damaged'):updater.unpack(b'not a zip',newer)
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as archive:archive.writestr('x/readme.md','hi')
        with self.assertRaisesRegex(UpdateError,'does not look like MOODI'):updater.unpack(buffer.getvalue(),newer)

    def test_install_keeps_old_files_and_leaves_the_rest(self):
        newer=bump(__version__)
        written=updater.install(updater.unpack(make_zip(newer),newer),self.app)
        self.assertEqual((self.app/'main.py').read_text(),'print("new main")\n')
        self.assertIn(newer,(self.app/'moodi'/'__init__.py').read_text())
        self.assertNotIn('requirements.txt',written)                      # unchanged files are left alone
        kept=self.app/'.update-backup'/__version__
        self.assertEqual((kept/'main.py').read_text(),'print("old main")\n')
        self.assertEqual((kept/'moodi'/'app.py').read_text(),'# old app\n')
        self.assertEqual((self.app/'.venv'/'bin'/'python').read_text(),'the real venv\n')
        self.assertEqual((self.app/'my-notes.txt').read_text(),'mine\n')
        if os.name!='nt':self.assertTrue(os.access(self.app/'start-linux.sh',os.X_OK))
        self.assertFalse(list(self.app.rglob('*.moodi-new')))

    def test_a_failed_install_puts_everything_back(self):
        (self.app/'docs').mkdir();(self.app/'docs'/'blocked').mkdir()      # a folder where a file must go
        files={'main.py':b'print("new main")\n','brand-new.py':b'x\n','docs/blocked':b'cannot write'}
        with self.assertRaisesRegex(UpdateError,'Nothing was changed'):updater.install(files,self.app)
        self.assertEqual((self.app/'main.py').read_text(),'print("old main")\n')
        self.assertFalse((self.app/'brand-new.py').exists())

    def test_update_backs_up_the_journal_first(self):
        self.store.add(mood='calm',intensity=3,pressure=1,note='before the update',quick=True)
        newer=bump(__version__)
        result=updater.update(self.store.db,self.journal,newer,fetch=lambda url,timeout=20:make_zip(newer),
                              app_folder=self.app,requirements=False)
        backup=Path(result['backup'])
        self.assertTrue(backup.is_file() and backup.parent==self.journal/'backups')
        copy=sqlite3.connect(backup)
        self.assertEqual(copy.execute('select note from entries').fetchall(),[('before the update',)])
        copy.close()
        self.assertEqual(self.store.db.execute('select count(*) from entries').fetchone()[0],1)
        self.assertEqual(result['version'],newer)
        # A damaged download changes nothing, but the journal was still backed up first.
        with self.assertRaises(UpdateError):
            updater.update(self.store.db,self.journal,bump(newer),fetch=lambda url,timeout=20:b'oops',app_folder=self.app,
                           requirements=False)
        self.assertIn(newer,(self.app/'moodi'/'__init__.py').read_text())

    def test_restart_command(self):
        command=updater.restart_command(['--autostart','--data-dir','x'],self.app)
        self.assertEqual(command[1:],[str(self.app/'main.py'),'--data-dir','x','--after-update'])
        self.assertEqual(command[0],sys.executable)

    def test_state_file(self):
        self.assertEqual(updater.load_state(self.journal),{})
        updater.save_state(self.journal,{'later_version':'9.9.9'})
        self.assertEqual(updater.load_state(self.journal),{'later_version':'9.9.9'})

    def test_new_moodi_waits_for_the_old_one(self):
        import main
        lock=self.journal/'instance.lock'
        first=lock.open('a+b');main.lock_instance(first)
        second=lock.open('a+b')
        with self.assertRaises(OSError):main.lock_instance(second)
        threading.Timer(.8,first.close).start()
        started=time.monotonic();main.lock_instance(second,wait_seconds=10)
        self.assertGreater(time.monotonic()-started,.5)
        second.close()


if __name__=='__main__':
    unittest.main()
