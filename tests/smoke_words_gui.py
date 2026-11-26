"""MOODI drops by every 20 minutes with kind words that fit the last feeling. Temporary journal."""
from datetime import datetime, timedelta
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store
from moodi import words


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;app.companion.stay=False  # these tests check the walk-away behaviour
        c.walk_duration_ms=0;c.words_ms=60000
        def labels(widget):
            for child in widget.winfo_children():
                if isinstance(child,tk.Label):yield child.cget('text')
                yield from labels(child)
        def tick():
            root.after_cancel(app.tick_id);app.tick();root.update()
        def drop_by():
            """Twenty minutes pass; the application timer brings MOODI in."""
            assert c.state=='away'
            c.next_visit=0;tick();root.update()
            assert c.state=='present' and c.bubble_mode=='words',(c.state,c.bubble_mode)
            said=list(labels(c.bubble))
            c.dismiss();root.update();assert c.state=='away'
            return said
        try:
            root.update()
            # No feeling recorded yet: only the reminder to drink something.
            said=drop_by()
            assert words.HYDRATE in said and len([t for t in said if t in sum(words.WORDS.values(),[])])==0,said
            assert 1195<=c.next_visit-time.monotonic()<=1200,'The next visit is 20 minutes later'
            # The user says they are sad (through the bubble, with a reason).
            c.ask();root.update()
            c.choose('sadness');c.pressure.set('3');c.update_box.insert('1.0','The experiment failed again.');c.save();root.update()
            assert store.latest()['mood']=='sadness' and 1195<=c.next_visit-time.monotonic()<=1200
            c.dismiss();root.update()
            # For the next hour every visit brings a line for sadness, never the same twice running, plus the reminder.
            heard=[]
            for _ in range(3):
                said=drop_by()
                line=[t for t in said if t in words.WORDS['sadness']]
                assert len(line)==1 and words.HYDRATE in said,said
                assert said.index(line[0])<said.index(words.HYDRATE),'The words for the feeling come first'
                heard.append(line[0])
            assert heard[0]!=heard[1] and heard[1]!=heard[2],heard
            # The visit does not count as a check-in and does not move the check-in clock.
            assert len(store.entries(datetime.now().astimezone().date().isoformat()))==1
            assert app.schedule.remaining()>3500
            # After the hour the feeling no longer applies.
            old=(datetime.now().astimezone()-timedelta(minutes=75)).isoformat()
            store.db.execute('UPDATE entries SET timestamp=?',(old,));store.db.commit()
            said=drop_by()
            assert not [t for t in said if t in words.WORDS['sadness']] and words.HYDRATE in said
            # Each feeling the user asked about gets its own words.
            for mood in ('motivated','joy','anxiety','demotivated','anger'):
                store.add(mood=mood,intensity=3,pressure=2);app.refresh()
                said=drop_by()
                assert [t for t in said if t in words.WORDS[mood]],(mood,said)
                assert c.character.mood==mood
            # A check-in that is due takes over from the words; the words bubble leaves by itself otherwise.
            c.next_visit=0;tick();assert c.bubble_mode=='words'
            app.schedule.next_due=0;tick()
            assert c.bubble_mode=='checkin' and not c.visiting
            c.dismiss();root.update()
            c.words_ms=300;c.next_visit=0;tick();assert c.bubble_mode=='words'
            deadline=time.monotonic()+5
            while c.state!='away' and time.monotonic()<deadline:root.update();time.sleep(.01)
            assert c.state=='away' and c.bubble is None,'MOODI walks off after a moment'
            # Switched off or paused: no visits.
            app.visits_var.set(False);app.toggle_visits();c.next_visit=0;tick();assert c.state=='away'
            assert not errors,errors
            print('Words passed: reminder alone, words for the feeling for one hour, a different line each time, every 20 minutes, check-in priority, leaves by itself, switch.')
        finally:app.quit()

if __name__=='__main__':main()
