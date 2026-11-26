"""Real timed walking lifecycle test; uses only a temporary local journal."""
from pathlib import Path
from datetime import date
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;app.companion.stay=False  # these tests check the walk-away behaviour
        positions=[]
        def until(predicate,timeout=7):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                root.update();positions.append(root.winfo_x())
                if predicate():return
                time.sleep(.02)
            raise AssertionError(f'Timeout: companion is {c.state}, bubble is {c.bubble_mode}')
        def tick():
            root.after_cancel(app.tick_id);app.tick();root.update()
        try:
            root.update()
            assert c.state=='away' and root.state()=='withdrawn'
            assert app.controls.winfo_exists()
            store.save_settings({'last_summary_day':date.today().isoformat()});app.settings=store.settings()
            played=[];original_play=c.character.play
            def recording(name,*args,**kwargs):
                played.append(name);return original_play(name,*args,**kwargs)
            c.character.play=recording
            c.ask();assert c.state=='entering' and c.character.walking
            assert c.bubble is None
            before=c.character.frame_key
            until(lambda:len(positions)>7)
            after=c.character.frame_key
            assert before!=after,'Feet must animate; movement cannot be just sliding'
            until(lambda:c.state=='present')
            print('Walk samples:',len(positions),'distinct:',len(set(positions)),positions[:12],positions[-12:],flush=True)
            assert len(set(positions))>5,'Window must visibly travel from the screen edge'
            assert c.bubble_mode=='checkin' and root.winfo_viewable()
            assert not c.character.walking and c.character.direction==1
            assert positions[0]<0 and root.winfo_x()==c.home_x(),'Must walk in from the LEFT edge to the bottom-left corner'
            assert root.winfo_y()+root.winfo_height()>root.winfo_screenheight()*.7,'Must walk along the bottom of the screen'
            c.choose('joy');c.pressure.set('2');c.save()
            assert c.bubble_mode=='thanks' and store.latest()['mood']=='joy'
            until(lambda:c.state=='away')
            assert root.state()=='withdrawn' and c.bubble is None
            assert played[:5]==['land','wave','love','wave','hop'],played
            assert 3590<app.schedule.remaining()<=3600
            # Force the next hour due; this is the actual application timer path.
            app.schedule.next_due=0;tick()
            assert c.state=='entering'
            tick();assert c.state=='entering'
            until(lambda:c.state=='present')
            assert c.bubble_mode=='checkin'
            c.snooze();assert c.state=='exiting'
            until(lambda:c.state=='away')
            assert 590<=app.schedule.remaining()<=600
            assert len(store.entries(date.today().isoformat()))==1
            # A new invitation can reverse an exit without a stale departure callback.
            c.ask();until(lambda:c.state=='present')
            c.dismiss();assert c.state=='exiting'
            c.ask();assert c.state=='entering'
            until(lambda:c.state=='present')
            c.choose('sadness');c.pressure.set('4');c.add_more()
            assert app.checkin and app.checkin.mood.get()=='sadness'
            app.checkin.fields['note'].insert('1.0','A fictional deadline update.')
            app.checkin.save()
            until(lambda:c.state=='away')
            assert store.latest()['note']=='A fictional deadline update.'
            assert len(store.entries(date.today().isoformat()))==2
            assert app.controls.winfo_exists()
            assert not errors,errors
            print('Timed walk passed: animated feet, land + hello wave, goodbye wave + hop, entry from edge, quick update, automatic exit, next-hour return, snooze, reversal, full-form completion, off-screen controls.')
        finally:app.quit()

if __name__=='__main__':main()
