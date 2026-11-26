"""To-do list in the check-in bubble and in its own window; twelve feelings in the bubble."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App, TodoList
from moodi.core import Store, MOODS


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;app.companion.stay=False  # these tests check the walk-away behaviour
        c.walk_duration_ms=0
        def settle(seconds=.2):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        def descendants(widget):
            for child in widget.winfo_children():
                yield child;yield from descendants(child)
        def ticks(view):
            return [w for w in descendants(view.rows) if isinstance(w,tk.Checkbutton)]
        try:
            store.add_todo('Write the intro');store.add_todo('Email supervisor')
            c.ask();settle()
            # Twelve feelings, all inside the bubble, and the bubble on the screen.
            assert len(c.mood_buttons)==len(MOODS)==12
            bubble=c.bubble
            assert bubble.winfo_x()>=0 and bubble.winfo_y()>=0
            assert bubble.winfo_y()+bubble.winfo_height()<=root.winfo_screenheight()
            assert bubble.winfo_x()+bubble.winfo_width()<=root.winfo_screenwidth()
            for widget in descendants(bubble):
                if isinstance(widget,(tk.Button,tk.Checkbutton,tk.Entry,tk.Text)):
                    assert widget.winfo_viewable(),widget
                    assert widget.winfo_rootx()+widget.winfo_width()<=bubble.winfo_rootx()+bubble.winfo_width(),widget
                    assert widget.winfo_rooty()+widget.winfo_height()<=bubble.winfo_rooty()+bubble.winfo_height(),widget
            for mood in ('motivated','demotivated','productive','unproductive'):
                c.choose(mood);root.update();assert c.character.mood==mood
            # The list is in the pop-up.
            panel=c.todo_panel
            assert [w.cget('text') for w in ticks(panel)]==['Write the intro','Email supervisor']
            assert panel.count.get()=='2 to do · 0 done today'
            # Typing a task: click in the field (the bubble takes the keyboard), Enter adds it.
            panel.entry.event_generate('<Button-1>',x=4,y=4);settle()
            assert c.bubble_typing and panel.entry.focus_get() is panel.entry
            panel.new_task.set('Book the room');panel.entry.event_generate('<Return>');settle()
            assert [t['text'] for t in store.todos()][-1]=='Book the room'
            assert len(ticks(c.todo_panel))==3
            panel.add();assert 'Write the task' in panel.message.get() and len(store.todos())==3
            # Tick one: it is saved, struck through, moved below the open ones, and MOODI cheers.
            hearts_before=len(c.hearts.active)
            ticks(panel)[0].invoke();settle(.1)
            tasks=store.todos()
            assert [(t['text'],t['done']) for t in tasks]==[('Email supervisor',False),('Book the room',False),('Write the intro',True)]
            last=ticks(panel)[-1]
            assert last.cget('text')=='Write the intro' and 'overstrike' in str(last.cget('font'))
            assert panel.count.get()=='2 to do · 1 done today'
            assert len(c.hearts.active)>hearts_before,'A ticked task earns hearts'
            assert c.bubble_mode=='checkin','Ticking does not close the check-in'
            # Untick puts it back.
            ticks(panel)[-1].invoke();settle(.1)
            assert not any(t['done'] for t in store.todos())
            # The bubble lists every task, however many there are.
            for n in range(5):store.add_todo(f'Extra task {n+1}')
            app.todos_changed();settle()
            assert len(ticks(c.todo_panel))==8
            assert not any(isinstance(w,tk.Label) and 'more' in w.cget('text') for w in descendants(c.todo_panel.rows))
            assert not c.todo_panel.scrolling and c.bubble.winfo_y()>=0
            assert all(w.winfo_viewable() for w in ticks(c.todo_panel)),'Eight tasks are all in view'
            # A very long list scrolls inside the bubble, and the bubble still fits on the screen.
            extra=[store.add_todo(f'Long list task {n+1}') for n in range(30)]
            app.todos_changed();settle()
            panel=c.todo_panel
            assert len(ticks(panel))==38 and panel.scrolling and panel.bar.winfo_viewable()
            assert 0<=c.bubble.winfo_y() and c.bubble.winfo_y()+c.bubble.winfo_height()<=root.winfo_screenheight()
            assert panel.entry.winfo_viewable() and panel.entry.winfo_rooty()+panel.entry.winfo_height()<=c.bubble.winfo_rooty()+c.bubble.winfo_height()
            top=panel.viewport.yview()[0];panel.viewport.event_generate('<Button-5>');settle(.05)
            assert panel.viewport.yview()[0]>top,'The mouse wheel scrolls the tasks'
            for todo_id in extra:store.delete_todo(todo_id)
            app.todos_changed();settle()
            assert not c.todo_panel.scrolling and len(ticks(c.todo_panel))==8
            # The full window shows everything and stays in step with the bubble.
            app.open_todos();settle()
            full=[v for v in app.todo_views if v.full][0]
            assert len(ticks(full))==8 and app.todo_window.winfo_viewable()
            ticks(full)[1].invoke();settle(.1)
            assert store.todos()[-1]['text']=='Email supervisor' and store.todos()[-1]['done']
            assert ticks(c.todo_panel)[0].cget('text')=='Write the intro' and len(ticks(c.todo_panel))==8
            full.remove(store.todos()[0]['id']);settle(.1)
            assert 'Write the intro' not in [t['text'] for t in store.todos()]
            full.clear();settle(.1)
            assert all(not t['done'] for t in store.todos()) and len(store.todos())==6
            # Saving a check-in still works with the list beside it, and the list is back next time.
            c.choose('productive');c.pressure.set('1');c.save();root.update()
            assert store.latest()['mood']=='productive' and c.bubble_mode=='thanks'
            c.dismiss();c.ask();settle()
            assert len(ticks(c.todo_panel))==6
            app.todo_window.destroy();app.todos_changed()
            assert all(v.winfo_exists() for v in app.todo_views)
            assert not errors,errors
            print('To-do passed: twelve feelings fit the bubble, list in the bubble, add by typing, tick and untick, cheer, whole list shown (scrolls when long), full window in step, remove, clear.')
        finally:app.quit()

if __name__=='__main__':main()
