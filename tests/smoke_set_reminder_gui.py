"""Reminders the user asks for: "Hey MOODI, I have a deadline at 10:00 pm. Remind me in 5 minutes
and make sure that I have submitted at the deadline." Typed in the quick box, the Ask window or the
to-do list. MOODI comes at the reminder time, and at the deadline asks whether it was submitted."""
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


def words(widget):
    return ' '.join(w.cget('text') for w in descendants(widget) if isinstance(w,tk.Label))


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion
        c.walk_duration_ms=0
        store.save_settings({'paused':True});app.settings=store.settings()     # no hourly check-ins in the way
        def settle(seconds=.25):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        def wait_for(kind,tries=30):
            for _ in range(tries):
                if c.reply and c.reply.get('kind')==kind and c.bubble is not None:return c.reply
                if c.bubble is not None and not (c.reply and c.reply.get('kind') in c.URGENT):c.dismiss()
                settle(.15);c.deliver_mail()
            return None
        try:
            settle(.5)
            now=datetime.now().astimezone().replace(second=0,microsecond=0)
            deadline=now+timedelta(hours=3)
            clock=f"{deadline.hour%12 or 12}:{deadline.minute:02d} {'pm' if deadline.hour>=12 else 'am'}"
            # 1. In the quick box, with no feeling chosen: set, and nothing saved as a check-in.
            c.ask();settle()
            c.update_box.insert('1.0',f'Hey MOODI, I have a deadline at {clock}. Remind me in 5 minutes and make sure '
                                      'that I have submited at the deadline.')
            c.save();settle()
            assert store.latest() is None,'A reminder is not a check-in'
            said=c.status.get()
            assert said.startswith('I put "Deadline at') and "I'll remind you at" in said and 'check that you submitted it' in said,said
            assert c.update_box.get('1.0','end').strip()=='','The box is cleared once the reminder is set'
            task=[t for t in store.todos() if t['text'].startswith('Deadline at')][0]
            assert task['due']==deadline.strftime('%Y-%m-%dT%H:%M'),task['due']
            pending=store.pending_reminders()
            assert [(r['kind'],r['todo_id']) for r in pending]==[('remind',task['id']),('check',task['id'])],pending
            assert pending[0]['at']==(now+timedelta(minutes=5)).replace(tzinfo=None).isoformat(timespec='seconds')
            # Something MOODI cannot work out is said, and the words stay.
            c.update_box.insert('1.0','Remind me');c.save();settle()
            assert 'When should I remind you' in c.status.get() and c.update_box.get('1.0','end').strip()=='Remind me'
            c.update_box.delete('1.0','end')
            # 2. The reminder time comes while the check-in bubble is open and nobody is typing: MOODI makes room.
            app.check_reminders(now+timedelta(minutes=5));settle(.4)
            r=wait_for('reminder')
            assert r and r['todo_id']==task['id'],r
            text=words(c.bubble)
            assert f'friendly reminder that "Deadline at {clock}" is due at {clock}, in 2 hours and 55 minutes' in text,text
            assert buttons(c.bubble,'Done!') and buttons(c.bubble,'Thanks') and buttons(c.bubble,'Again in 10 min')
            assert c.waits_for_answer()
            app.check_reminders(now+timedelta(minutes=6));settle()
            assert store.due_reminders(now+timedelta(minutes=6))==[],'Each reminder comes once'
            # Again in 10 minutes.
            buttons(c.bubble,'Again in 10 min')[0].invoke();settle()
            again=[r for r in store.pending_reminders() if r['kind']=='remind']
            assert len(again)==1 and again[0]['todo_id']==task['id'],again
            # 3. At the deadline: "Did you submit it?" Not yet, then MOODI asks again 15 minutes later.
            store.finish_reminder(again[0]['id'])
            app.check_reminders(deadline);settle(.4)
            r=wait_for('check')
            assert r and 'Did you submit it?' in words(c.bubble) and buttons(c.bubble,'Yes, submitted!') and buttons(c.bubble,'Not yet')
            buttons(c.bubble,'Not yet')[0].invoke();settle(.3)
            assert store.todo(task['id'])['status']=='not done yet'
            r=wait_for('late')
            assert r and 'no stress' in words(c.bubble) and 'again in 15 minutes' in words(c.bubble) and buttons(c.bubble,'Move the deadline'),words(c.bubble)
            buttons(c.bubble,'Okay')[0].invoke();settle()
            later=[r for r in store.pending_reminders() if r['kind']=='check']
            assert len(later)==1,later
            app.check_reminders(datetime.fromisoformat(later[0]['at']).astimezone());settle(.4)
            r=wait_for('check')
            assert r,'MOODI asks again'
            buttons(c.bubble,'Yes, submitted!')[0].invoke();settle(.4)
            assert store.todo(task['id'])['done'],'Submitted: the task is ticked off'
            # 4. A finished task needs no more reminders.
            store.add_reminder('Deadline',deadline+timedelta(minutes=30),'check',task['id'])
            c.mail.clear()
            if c.bubble is not None:c.dismiss()
            settle(.3);app.check_reminders(deadline+timedelta(minutes=31));settle(.3)
            assert not any(m['kind'] in ('check','reminder') for m in c.mail) and not (c.reply and c.reply.get('kind')=='check')
            # 5. In the Ask window and in the to-do list.
            app.open_ask();settle()
            result=app.ask_window.ask('Remind me in 10 minutes to drink water')
            assert result['found'] and "I'll remind you to drink water at" in app.ask_window.log.get('1.0','end'),result
            water=[r for r in store.pending_reminders() if r['text']=='Drink water']
            assert water and water[0]['todo_id'] is None
            app.ask_window.window.destroy();settle()
            app.open_todos();settle()
            view=[v for v in app.todo_views if v.winfo_exists() and v.full][-1]
            view.new_task.set('Submit the poster at 11:58 pm, remind me 30 minutes before');view.add();settle()
            poster=[t for t in store.todos() if t['text'].startswith('Submit the poster')]
            assert poster and poster[0]['due'].endswith('T23:58') and 'remind you at 11:28 pm' in view.message.get(),view.message.get()
            assert view.new_task.get()==''
            assert poster[0]['reminded_at'],'A reminder 30 minutes before replaces the automatic one an hour before'
            assert not store.todo(task['id'])['reminded_at'] or store.todo(task['id'])['done'],'A reminder hours earlier does not'
            app.todo_window.destroy();settle()
            # 6. A reminder with nothing on the list: Thanks, MOODI.
            c.mail.clear()
            if c.bubble is not None:c.dismiss()
            app.check_reminders(datetime.fromisoformat(water[0]['at']).astimezone());settle(.4)
            r=wait_for('reminder')
            assert r and 'Friendly reminder' in words(c.bubble) and 'remind you: drink water' in words(c.bubble),words(c.bubble)
            assert buttons(c.bubble,'Thanks, MOODI') and not buttons(c.bubble,'Done!')
            b=c.bubble;b.update_idletasks()
            assert b.winfo_x()>=0 and b.winfo_y()>=0 and b.winfo_x()+b.winfo_width()<=b.winfo_screenwidth()
            buttons(c.bubble,'Thanks, MOODI')[0].invoke();settle()
            assert not errors,errors
            print('Set reminder passed: the example sentence sets a to-do, a reminder in 5 minutes and a check at the deadline, '
                  'with no check-in saved; MOODI makes room for it, Again in 10 min, Not yet asks again in 15 minutes, '
                  'Yes ticks the task, finished tasks are left alone, also from the Ask window and the to-do list.')
        finally:app.quit()

if __name__=='__main__':main()
