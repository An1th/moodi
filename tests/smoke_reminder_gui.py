"""A deadline with a time: an hour before it, MOODI walks up, says what is due and asks how it is going.
Done ticks the task, On track and Running behind are kept under the task, and Running behind
offers to move the deadline. The reminder comes once, even while prompts are paused."""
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


def descendants(widget):
    for child in widget.winfo_children():
        yield child;yield from descendants(child)


def buttons(widget,text):
    return [w for w in descendants(widget) if isinstance(w,tk.Button) and w.cget('text')==text]


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion
        c.walk_duration_ms=0
        def settle(seconds=.25):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        def reminder(now):
            app.check_due_soon(now);settle(.4)
            return c.reply if c.reply and c.reply.get('kind')=='soon' else None
        try:
            settle(.5)
            now=datetime.now().astimezone().replace(second=0,microsecond=0)
            earlier=now-timedelta(hours=3)
            # Typing a task with a time keeps the time.
            app.open_todos();settle()
            view=[v for v in app.todo_views if v.full][-1]
            view.new_task.set('Submit the poster at 11:45 pm');view.add();settle()
            poster=[t for t in store.todos() if t['text'].startswith('Submit the poster')][0]
            assert poster['due'].endswith('T23:45'),poster['due']
            assert any('at 11:45 pm' in w.cget('text') for w in descendants(view.rows) if isinstance(w,tk.Checkbutton))
            app.todo_window.destroy();settle()
            # Three deadlines in about an hour.
            report=store.add_todo('Send the report',when=earlier,due=now+timedelta(minutes=58))
            slides=store.add_todo('Finish the slides',when=earlier,due=now+timedelta(minutes=55))
            form=store.add_todo('Hand in the form',when=earlier,due=now+timedelta(minutes=50))
            later=store.add_todo('Call the bank',when=earlier,due=now+timedelta(hours=3))
            # Prompts paused: a deadline with a time still gets its reminder.
            app.settings=store.save_settings({'paused':True}) or store.settings()
            r=reminder(now)
            assert r and r['todo_id']==form,'The soonest deadline comes first: '+repr(r)
            assert c.bubble is not None and c.waits_for_answer()
            text=' '.join(w.cget('text') for w in descendants(c.bubble) if isinstance(w,tk.Label))
            assert 'friendly reminder that "Hand in the form" is due at' in text and 'in 50 minutes' in text,text
            assert 'How is it going?' in text and any(h in text for h in ('Hey there!','Hi!','Hey you!')),text
            for name in ('Done!','On track','Running behind'):
                assert buttons(c.bubble,name),name
            b=c.bubble;b.update_idletasks()
            assert b.winfo_x()>=0 and b.winfo_y()>=0 and b.winfo_x()+b.winfo_width()<=b.winfo_screenwidth(),'The bubble fits on screen'
            row=buttons(c.bubble,'Running behind')[0]
            assert row.winfo_x()+row.winfo_width()<=row.master.winfo_width()+1,'All three answers fit in the bubble'
            # Every task with a time is marked, so nothing is asked twice.
            assert all(t['reminded_at'] for t in store.todos() if t['id'] in (report,slides,form))
            assert not [t for t in store.todos() if t['id']==later][0]['reminded_at']
            # Done: the task is ticked, MOODI cheers.
            buttons(c.bubble,'Done!')[0].invoke();settle(.4)
            assert [t for t in store.todos() if t['id']==form][0]['done']
            # The next one: On track.
            for _ in range(20):
                if c.reply and c.reply.get('kind')=='soon':break
                if c.bubble is not None:c.dismiss()
                settle(.2);c.deliver_mail()
            assert c.reply and c.reply['kind']=='soon' and c.reply['todo_id']==slides,c.reply
            buttons(c.bubble,'On track')[0].invoke();settle(.3)
            assert [t for t in store.todos() if t['id']==slides][0]['status']=='on track'
            for _ in range(20):
                if c.reply and c.reply.get('kind')=='soon':break
                if c.bubble is not None:c.dismiss()
                settle(.2);c.deliver_mail()
            assert c.reply and c.reply['todo_id']==report
            buttons(c.bubble,'Running behind')[0].invoke();settle(.3)
            assert [t for t in store.todos() if t['id']==report][0]['status']=='running behind'
            for _ in range(20):
                if c.reply and c.reply.get('kind')=='behind':break
                if c.bubble is not None and not (c.reply and c.reply.get('kind')=='behind'):c.dismiss()
                settle(.2);c.deliver_mail()
            assert c.reply and c.reply['kind']=='behind' and buttons(c.bubble,'Move the deadline')
            buttons(c.bubble,'Move the deadline')[0].invoke();settle(.4)
            view=[v for v in app.todo_views if v.winfo_exists() and v.full][-1]
            shown=view.edit_due.get()
            assert view.editing==report and (shown.endswith(' am') or shown.endswith(' pm')),shown
            view.edit_due.set('tomorrow at 10 am');view.save_edit();settle()
            moved=[t for t in store.todos() if t['id']==report][0]
            assert moved['due'].endswith('T10:00') and moved['reminded_at'] is None and moved['status'] is None,dict(moved)
            assert any('on track' in w.cget('text') for w in descendants(view.rows) if isinstance(w,tk.Checkbutton))
            app.todo_window.destroy();settle()
            # Nothing more to remind about now; the far deadline waits for its hour.
            c.mail.clear()
            if c.bubble is not None:c.dismiss()
            settle(.3);calls=[];real=c.remind_soon
            c.remind_soon=lambda task,now=None:(calls.append(task['id']),real(task,now))
            app.check_due_soon(now);assert calls==[],calls
            app.check_due_soon(now+timedelta(hours=2,minutes=1));assert calls==[later],calls
            assert not errors,errors
            print('Reminder passed: times kept from typed tasks, an hour-before visit even while paused, soonest first, '
                  'Done ticks, On track and Running behind kept under the task, Move the deadline opens the edit box, '
                  'a moved deadline gets a new reminder, each reminder only once.')
        finally:app.quit()

if __name__=='__main__':main()
