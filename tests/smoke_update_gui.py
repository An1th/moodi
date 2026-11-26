"""Updates on the desktop: MOODI says a new version is ready, Later waits a day, the
menu and control window offer the update, Update now backs up the journal, installs
the files and restarts, and the restarted MOODI says it is updated.

Uses a fake GitHub and a copy of the program folder, so nothing real changes."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi import updater, __version__
from moodi.app import App
from moodi.core import Store
from tests.test_updater import make_zip, bump


def main():
    newer=bump(__version__)
    pages={updater.RAW+'moodi/__init__.py':f"__version__ = '{newer}'\n".encode(),
           updater.RAW+f'docs/RELEASE-{newer}.md':b'# MOODI\n\n## New\n\nMOODI learned a new trick.\n'}
    restarts=[]
    def fetch(url,timeout=20):
        if url==updater.ZIP:return make_zip(newer)
        if url not in pages:raise updater.UpdateError('missing')
        return pages[url]
    saved=(updater.fetch,updater.restart,updater.APP_FOLDER,updater.install_requirements)
    with tempfile.TemporaryDirectory() as tmp:
        program=Path(tmp)/'moodi-desktop';(program/'moodi').mkdir(parents=True)
        (program/'main.py').write_text('old\n');(program/'moodi'/'__init__.py').write_text(f"__version__ = '{__version__}'\n")
        updater.fetch=fetch;updater.restart=lambda *a,**k:restarts.append(a);updater.APP_FOLDER=program
        updater.install_requirements=lambda *a,**k:True
        journal=Path(tmp)/'journal'
        errors=[]
        try:
            root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
            store=Store(journal);store.add(mood='calm',intensity=3,pressure=1,note='keep me',quick=True)
            app=App(root,store,start_prompt=False);c=app.companion
            def until(predicate,timeout=15,what=''):
                deadline=time.monotonic()+timeout
                while time.monotonic()<deadline:
                    if app.closed:
                        if predicate():return
                        raise AssertionError(f'MOODI closed while waiting for {what}')
                    root.update()
                    if predicate():return
                    time.sleep(.01)
                raise AssertionError(f'Timeout waiting for {what}: state {c.state}, bubble {c.bubble_mode}, said {c.said}')
            until(lambda:c.state=='present' and c.character.action is None,what='arrival')
            assert app.update_timer is None,'No automatic check while testing'
            # 1. A newer version: MOODI says so, with Update now and Later. It stays up until answered.
            app.check_updates()
            until(lambda:c.bubble_mode=='words' and c.reply and c.reply['kind']=='update',what='update bubble')
            assert c.said[0]==f'A new MOODI is ready: version {newer}.',c.said
            assert 'MOODI learned a new trick.' in c.said[1] and 'journal' in c.said[1]
            assert c.depart_timer is None,'The update offer waits for an answer'
            assert app.update_button.winfo_ismapped() and app.update_button.cget('text')==f'Update MOODI to {newer}'
            index=app.update_menu_index();assert c.menu.entrycget(index,'label')==f'Update MOODI to {newer}'
            # 2. Later: no reminder on the next automatic check, but the menu still offers it.
            c.later_update()
            until(lambda:c.bubble is None,what='later closes')
            assert updater.load_state(journal)['later_version']==newer
            app.check_updates()
            for _ in range(80):root.update();time.sleep(.01)
            assert c.bubble is None and not c.mail,'Later means no reminder for a day'
            # A check from the menu always shows it.
            c.menu.invoke(index)                                   # "Update MOODI to …" starts the update directly
            until(lambda:restarts,what='update and restart')
            until(lambda:app.closed,what='the old MOODI closes so the new one can start')
            assert (program/'main.py').read_text()=='print("new main")\n'
            assert (program/'.update-backup'/__version__/'main.py').read_text()=='old\n'
            backups=list((journal/'backups').glob(f'journal-*-before-{__version__}.sqlite3'))
            assert len(backups)==1,backups
            state=updater.load_state(journal)
            assert state['just_updated']==newer and 'later_version' not in state
            # 3. The restarted MOODI says it is updated, once.
            root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
            store=Store(journal);app=App(root,store,start_prompt=False);c=app.companion
            until(lambda:c.bubble_mode=='words' and c.said[0].startswith('I am updated to version'),what='updated note')
            assert 'journal is just as you left it' in c.said[1]
            notes=[tuple(r) for r in store.db.execute('select note from entries')];assert notes==[('keep me',)],notes
            assert 'just_updated' not in updater.load_state(journal)
            c.dismiss()
            # 4. Up to date: a manual check says so; an automatic one stays quiet.
            pages[updater.RAW+'moodi/__init__.py']=f"__version__ = '{__version__}'\n".encode()
            app.check_updates(manual=True)
            until(lambda:c.bubble_mode=='words' and 'up to date' in c.said[0],what='up to date note')
            assert not app.update_button.winfo_ismapped()
            assert c.menu.entrycget(app.update_menu_index(),'label')=='Check for updates'
            c.dismiss()
            # 5. No internet: a manual check explains; nothing breaks.
            def offline(url,timeout=20):raise updater.UpdateError('MOODI could not reach GitHub. Check your internet connection.')
            updater.fetch=offline
            app.check_updates(manual=True)
            until(lambda:c.bubble_mode=='words' and c.said[0]=='I could not check for updates.',what='offline note')
            assert 'internet' in c.said[1]
            c.dismiss()
            # 6. A failed download keeps the old version and says so.
            app.update_info={'version':bump(newer),'notes':''}
            updater.fetch=lambda url,timeout=20:b'broken'
            app.update_now()
            until(lambda:c.bubble_mode=='words' and c.said[0]=='The update did not work.',what='failed update note')
            assert 'journal is safe' in c.said[1] and not app.closed and not app.updating
            if errors:raise AssertionError(errors[0])
            app.quit()
        finally:
            updater.fetch,updater.restart,updater.APP_FOLDER,updater.install_requirements=saved
    print('Update passed: offer with notes, waits for an answer, Later, menu and control-window button, journal backup, '
          'install and restart, updated note, up-to-date and offline messages, failed download.')


if __name__=='__main__':
    main()
