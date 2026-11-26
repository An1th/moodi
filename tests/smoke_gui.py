"""Run explicitly in a graphical session: python3 tests/smoke_gui.py.
Uses a temporary journal, never the user's real journal.
"""
from datetime import date
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.core import Store, MOODS
from moodi.app import App

def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk()
        root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);app.companion.walk_duration_ms=0;app.companion.stay=False  # these tests check the walk-away behaviour
        def tick():
            root.after_cancel(app.tick_id);app.tick();root.update()
        try:
            root.update()
            assert app.controls.winfo_exists()
            assert app.companion.state=='away'
            app.open_checkin();c=app.checkin;root.update();c.window.withdraw()
            for mood in MOODS:
                c.mood.set(mood);c.change_mood();root.update()
            c.mood.set('anxiety');c.change_mood();c.topic.set('Test project');c.pressure.set(5)
            c.fields['note'].insert('1.0','A deadline feels close.')
            c.fields['idea'].insert('1.0','Try breaking the task down.')
            c.fields['progress'].insert('1.0','Completed the outline.')
            c.save();root.update()
            assert app.checkin is None
            assert store.latest()['mood']=='anxiety'
            assert store.latest()['idea']=='Try breaking the task down.'
            assert app.character.mood=='anxiety'
            app.open_journal();app.journal.window.withdraw();root.update()
            assert 'Completed the outline.' in app.journal.markdown
            assert 'Test project' in app.journal.summary.get('1.0','end')
            ids=app.journal.tree.get_children();assert len(ids)==1
            app.journal.tree.selection_set(ids[0]);app.journal.show_detail()
            assert 'A deadline feels close.' in app.journal.detail.get('1.0','end')
            export=Path(tmp)/'summary.md';app.journal.write_export(export,app.journal.markdown)
            assert export.read_text(encoding='utf-8')==app.journal.markdown
            app.open_settings();app.settings_window.withdraw();root.update();app.settings_window.destroy()
            app.open_checkin();app.checkin.window.withdraw();root.update();app.checkin.snooze()
            assert 590<=app.schedule.remaining()<=600
            assert len(store.entries(date.today().isoformat()))==1
            app.paused_var.set(True);app.toggle_pause();app.schedule.next_due=0;tick()
            assert app.checkin is None
            app.paused_var.set(False);app.toggle_pause()
            store.save_settings({'last_summary_day':date.today().isoformat()});app.settings=store.settings()
            app.schedule.next_due=0;tick();assert app.companion.bubble_mode=='checkin'
            first=app.companion.bubble;tick();assert app.companion.bubble is first
            app.companion.dismiss()
            store.save_settings({'summary_time':'00:00','last_summary_day':''});app.settings=store.settings()
            tick();assert store.settings()['last_summary_day']==date.today().isoformat()
            assert app.companion.bubble_mode=='summary'
            assert app.journal.window.winfo_exists()
            app.companion.dismiss()
            app.journal.tree.selection_set(ids[0])
            with patch('moodi.app.messagebox.askyesno',return_value=True):app.journal.delete_selected()
            root.update()
            assert not store.entries(date.today().isoformat())
            assert 'No check-ins recorded' in app.journal.markdown
            assert app.character.mood=='calm'
            assert not errors,errors
            print('GUI smoke test passed: all twelve characters, check-in, summary, export, snooze, pause, reminder, daily prompt, deletion.')
        finally:app.quit()

if __name__=='__main__':main()
