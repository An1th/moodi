"""Graphical report tests with fictional entries and a mocked local model (no Ollama needed)."""
from pathlib import Path
import json
import sys
import tempfile
import time
import tkinter as tk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store
from moodi.insights import fingerprint
from moodi.report_ui import AIWindow, ShareWindow
from test_reports import entries, RESULT
from datetime import datetime
from PIL import Image


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();store=Store(Path(tmp));app=App(root,store,start_prompt=False);app.companion.walk_duration_ms=0;app.companion.stay=False  # these tests check the walk-away behaviour
        root.report_callback_exception=lambda *args:errors.append(args)
        try:
            for row in entries():
                store.add(**{k:row[k] for k in ('mood','intensity','pressure','topic','note','idea','progress')},when=datetime.fromisoformat(row['timestamp']))
            app.open_journal();journal=app.journal;journal.day.set('2026-11-02');journal.refresh();root.update()
            assert journal.visual_preview.cget('image')
            with patch('moodi.report_ui.local_models',return_value=['llama3.2:latest','gemma3:4b']):
                ai=AIWindow(journal)
                end=time.monotonic()+3
                while 'Ready' not in ai.status.get() and time.monotonic()<end:
                    root.update();time.sleep(.02)
            assert 'Ready' in ai.status.get() and ai.model.get()=='llama3.2'
            assert tuple(ai.model_box.cget('values'))==('llama3.2:latest','gemma3:4b')
            # Notes are included by default (they stay local) and can be switched off.
            assert 'SECRET PROJECT' in ai.preview.get('1.0','end')
            ai.includes.set(False);ai.update_preview()
            assert 'SECRET PROJECT' not in ai.preview.get('1.0','end')
            with patch('moodi.report_ui.generate_local',return_value=RESULT) as mock,\
                 patch('moodi.report_ui.scene_prompt_local',return_value='A cosy desk at dusk with papers and tea.'):
                ai.start()
                end=time.monotonic()+5
                while ai.busy and time.monotonic()<end:
                    root.update();time.sleep(.02)
                assert not ai.busy
                assert mock.call_args.args[1]=='llama3.2'
                assert 'SECRET' not in json.dumps(mock.call_args.args[0])
            # The comic window opens from the reflection window and saves a PNG.
            from moodi.report_ui import ComicWindow
            comic=ComicWindow(journal);root.update()
            assert comic.image.size==(1080,1350)
            comic.format.set('Story · 1080 × 1920');comic.redraw();root.update()
            assert comic.image.size==(1080,1920)
            picture=Path(tmp)/'comic.png'
            with patch('moodi.report_ui.filedialog.asksaveasfilename',return_value=str(picture)):comic.export()
            with Image.open(picture) as image:assert image.size==(1080,1920)
            # Prompt of the day: written with the reflection, shown under it, copied with one button.
            report=store.reflection('2026-11-02',fingerprint(store.entries('2026-11-02')))
            prompt=report['result']['image_prompt']
            assert prompt.startswith('Create an image of this scene. A cosy desk at dusk with papers and tea.'),prompt
            assert {k:v for k,v in report['result'].items() if k!='image_prompt'}==RESULT
            assert ai.prompt_box.get('1.0','end').strip()==prompt
            shown=ai.output.get('1.0','end')
            assert shown.index('A small next step')<shown.index('Prompt of the day') and prompt in shown
            assert 'Prompt of the day' in journal.markdown,'It is part of the daily report too'
            ai.copy_prompt();assert root.clipboard_get()==prompt and 'copied' in ai.status.get().lower()
            # Write it again with a description of the user; the reflection itself is untouched.
            ai.appearance.set('a person with curly hair')
            with patch('moodi.report_ui.scene_prompt_local',return_value='A sunny kitchen table with notebooks.') as scene_mock:
                ai.rewrite_prompt()
                end=time.monotonic()+5
                while ai.busy and time.monotonic()<end:root.update();time.sleep(.02)
                assert scene_mock.call_args.args[1]=='a person with curly hair'
            again=store.reflection('2026-11-02',fingerprint(store.entries('2026-11-02')))
            assert 'A sunny kitchen table' in again['result']['image_prompt'] and again['result']['reflection']==RESULT['reflection']
            assert 'A sunny kitchen table' in ai.prompt_box.get('1.0','end')
            assert store.settings()['appearance']=='a person with curly hair'
            # Without Ollama the prompt still comes, from a simple description.
            from moodi.report_ui import AIWindow as Window
            fallback=Window.write_prompt(ai.payload,'','llama3.2')
            assert fallback.startswith('Create an image of this scene.') and 'desk' in fallback
            import moodi.report_ui as report_ui
            assert not hasattr(report_ui,'PaintWindow'),'Paint my day is no longer a separate window'
            assert 'AI reflection' in journal.markdown
            assert report['model']=='llama3.2 (local)' and 'on this computer' in journal.markdown
            markdown=Path(tmp)/'day.md'
            with patch('moodi.app.filedialog.asksaveasfilename',return_value=str(markdown)):journal.export_summary()
            assert RESULT['reflection'] in markdown.read_text()
            share=ShareWindow(journal);root.update()
            assert share.image.size==(1080,1350)
            assert 'PRIVATE' not in share.caption.get()
            share.use_ai_caption();assert share.caption.get()==RESULT['caption']
            share.pressure.set(False);share.format.set('Story · 1080 × 1920');share.redraw();root.update()
            assert share.image.size==(1080,1920)
            path=Path(tmp)/'share.png'
            with patch('moodi.report_ui.filedialog.asksaveasfilename',return_value=str(path)):share.export()
            with Image.open(path) as image:assert image.size==(1080,1920)
            # Without Ollama the window explains how to set it up instead of failing.
            with patch('moodi.report_ui.local_models',side_effect=ValueError('Ollama is not running on this computer.')):
                ai2=AIWindow(journal)
                end=time.monotonic()+3
                while 'install.sh' not in ai2.status.get() and time.monotonic()<end:
                    root.update();time.sleep(.02)
            assert 'ollama pull' in ai2.status.get()
            assert not errors,errors
            print('Report GUI passed: visual tab, context controls, mocked local model, comic picture window, prompt of the day (copy, write again), Ollama setup hint, cache, Markdown, PNG preview/export.')
        finally:app.quit()

if __name__=='__main__':main()
