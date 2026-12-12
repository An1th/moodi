"""MOODI as a personal assistant on screen: edit a task and its deadline (window and bubble),
a quick update sorted into a to-do with a deadline, a question answered from the journal
without saving anything, the Ask MOODI window, and the daily deadline reminders."""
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
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;c.stay=False
        c.walk_duration_ms=0
        today=datetime.now().astimezone().date()
        def settle(seconds=.2):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        try:
            # 1. Edit a task in the full list: new words and a deadline in plain words.
            first=store.add_todo('Write the intro');store.add_todo('Email supervisor')
            app.open_todos();settle()
            view=app.todo_views[-1]
            assert len(buttons(view,'Edit'))==2,'Every open task has an edit button'
            buttons(view,'Edit')[0].invoke();settle()
            assert view.editing==first and view.edit_entry.winfo_viewable()
            view.edit_text.set('Write the introduction');view.edit_due.set('next week someday maybe')
            view.save_edit();settle()
            task=[t for t in store.todos() if t['id']==first][0]
            assert task['text']=='Write the introduction' and task['due']==(today+timedelta(days=7-today.weekday())).isoformat(),dict(task)
            buttons(view,'Edit')[0].invoke();settle()
            view.edit_due.set('blah');view.save_edit();settle()
            assert view.editing==first and 'could not read that date' in view.message.get()
            view.edit_due.set('');view.edit_entry.event_generate('<Return>');settle()
            assert view.editing is None and [t for t in store.todos() if t['id']==first][0]['due'] is None
            buttons(view,'Edit')[0].invoke();settle();view.edit_text.set('Changed my mind')
            view.edit_entry.event_generate('<Escape>');settle()
            assert view.editing is None and store.todos()[0]['text']=='Write the introduction'
            # Adding a task with a date in it keeps the deadline and shows it.
            view.new_task.set('Submit the abstract tomorrow');view.add();settle()
            added=[t for t in store.todos() if t['text'].startswith('Submit the abstract')][0]
            assert added['due']==(today+timedelta(days=1)).isoformat(),dict(added)
            assert any('due tomorrow' in w.cget('text') for w in descendants(view.rows) if isinstance(w,tk.Checkbutton))
            app.todo_window.destroy();settle()
            # 2. The bubble list has the edit button too, and the edit box works there.
            c.ask();settle()
            panel=c.todo_panel
            assert buttons(panel,'Edit') and not buttons(panel,'×')
            buttons(panel,'Edit')[0].invoke();settle()
            assert panel.editing is not None and panel.edit_entry.winfo_viewable()
            panel.edit_entry.event_generate('<Button-1>',x=3,y=3);settle()
            assert c.bubble_typing,'Clicking the edit box in the bubble must ask for the keyboard'
            panel.edit_due.set('today');panel.save_edit();settle()
            assert panel.editing is None
            # 3. A quick update without "Add more": MOODI files each sentence where it belongs.
            c.dismiss();settle();c.ask();settle()
            c.update_box.insert('1.0','Thesis: finished chapter 2. Need to send it to Ana by Monday. Feeling tired but ok.')
            c.choose('calm')
            c.pressure.set('3');c.save();settle()
            entry=store.latest()
            assert entry,c.status.get()
            assert entry['topic']=='Thesis' and entry['progress']=='finished chapter 2.' and entry['note']=='Feeling tired but ok.',dict(entry)
            sent=[t for t in store.todos() if t['text']=='Send it to Ana by Monday']
            assert sent and sent[0]['due'],'The task from the quick update is on the list with its deadline'
            assert c.bubble_mode=='noted' and c.filed.startswith('Filed as 1 to-do (due '),c.filed
            # 4. A question in the quick box is answered, and nothing is saved.
            c.dismiss();settle();c.ask();settle()
            latest=store.latest()['id']
            c.update_box.insert('1.0','Did I tell you about chapter 2?')
            c.save();settle()
            assert store.latest()['id']==latest,'A question must not be saved as a check-in'
            assert c.status.get().startswith('Yes.') and 'chapter 2' in c.status.get(),c.status.get()
            assert c.update_box.get('1.0','end').strip()=='' and app.questions[-1][0]=='Did I tell you about chapter 2?'
            # 5. The Ask MOODI window shows earlier questions and answers new ones.
            c.dismiss();settle();app.open_ask();settle()
            ask=app.ask_window
            log=ask.log.get('1.0','end')
            assert 'Did I tell you about chapter 2?' in log,log
            result=ask.ask("What's due this week?");settle()
            assert result['found']>=1 and 'Send it to Ana' in ask.log.get('1.0','end')
            ask.question.set('Did I mention the dentist?');ask.entry.event_generate('<Return>');settle()
            assert 'could not find' in ask.log.get('1.0','end')
            app.open_ask();settle();assert app.ask_window is ask,'A second open brings the same window back'
            ask.window.destroy();settle()
            # 6. Deadlines: the first visit of the day lists them, and only once.
            store.add_todo('Pay the rent',due=today)
            # MOODI's own clock (the tick) must not give today's list first: prompts paused, days cleared.
            store.save_settings({'paused':True,'last_deadline_day':'','last_due_nudge_day':''})
            app.settings=store.settings()
            if c.bubble is not None:c.dismiss()
            c.mail.clear();settle()
            calls=[];real=c.remind_deadlines
            c.remind_deadlines=lambda tasks,afternoon=False:(calls.append((tasks,afternoon)),real(tasks,afternoon))
            morning=datetime.combine(today,datetime.min.time()).astimezone().replace(hour=9)
            app.check_deadlines(morning.replace(hour=5));settle()
            assert not calls,'No reminders in the middle of the night'
            c.mail.clear();app.check_deadlines(morning);settle()
            assert app.settings['last_deadline_day']==today.isoformat() and len(calls)==1 and not calls[0][1]
            assert c.reply and c.reply['kind']=='deadlines' and c.bubble is not None,'The list arrives as a visit'
            assert 'Pay the rent: today' in c.reply['lines'] and 'Send it to Ana' in c.reply['lines'],c.reply
            assert buttons(c.bubble,'Open my to-do list') and buttons(c.bubble,'Got it') and c.waits_for_answer()
            buttons(c.bubble,'Open my to-do list')[0].invoke();settle()
            assert app.todo_window and app.todo_window.winfo_exists() and c.bubble is None
            app.todo_window.destroy();settle()
            app.check_deadlines(morning.replace(hour=11));settle()
            assert len(calls)==1,'Only one morning list a day'
            # Afternoon on the due day: one more nudge for what is due today only.
            app.check_deadlines(morning.replace(hour=15,minute=30));settle()
            assert len(calls)==2 and calls[1][1] and sorted(t['text'] for t in calls[1][0])==['Pay the rent','Write the introduction'],calls[-1]
            nudge=c.reply if c.reply and c.reply.get('kind')=='deadlines' else (c.mail[-1] if c.mail else None)
            assert nudge and nudge['head'].startswith('Today is the day'),nudge
            app.check_deadlines(morning.replace(hour=17));settle()
            assert len(calls)==2 and app.store.settings()['last_due_nudge_day']==today.isoformat(),'The afternoon nudge comes once'
            # A new day starts over.
            app.check_deadlines(morning+timedelta(days=1));settle()
            assert len(calls)==3
            assert not errors,errors
            print('Assistant passed: edit tasks and deadlines (window and bubble), quick update sorted into a dated to-do, '
                  'questions answered without saving, Ask MOODI window, morning and afternoon deadline reminders.')
        finally:app.quit()

if __name__=='__main__':main()
