"""The Weekly report window: a seven-column table of finished tasks, and the Sunday offer."""
from datetime import date, datetime, timedelta
from pathlib import Path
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
        c.walk_duration_ms=0
        def settle(seconds=.25):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        def labels(widget):
            for child in widget.winfo_children():
                if isinstance(child,tk.Label):yield child
                yield from labels(child)
        try:
            today=date.today();monday=today-timedelta(days=today.weekday())
            noon=lambda day:datetime.combine(day,datetime.min.time()).replace(hour=12).astimezone()
            for offset,text in ((0,'Read the manuscript'),(0,'Email Carlos'),(-7,'Task from last week')):
                todo=store.add_todo(text);store.set_todo_done(todo,True,when=noon(monday+timedelta(days=offset)))
            store.add_todo('Prepare the proposal')
            store.add(mood='sadness',intensity=3,pressure=3,topic='Paper',note='The referee report was harsh.',when=noon(monday))
            store.add(mood='motivated',intensity=3,pressure=2,idea='Try real light curves.',progress='Met Carlos.',when=noon(monday).replace(hour=15))
            assert any(app.companion.menu.entrycget(i,'label')=='Weekly report' for i in range(app.companion.menu.index('end')+1)
                       if app.companion.menu.type(i)=='command'),'Weekly report is its own menu entry'
            app.open_weekly();settle()
            weekly=app.weekly;window=weekly.window
            assert window.winfo_viewable() and window.title()=='MOODI · Weekly report'
            table=weekly.body.winfo_children()[0]
            assert table.grid_size()==(7,9),'Seven day columns: a heading row, then a title and a row for each of the four bands'
            heads=[[l.cget('text') for l in labels(table.grid_slaves(row=0,column=i)[0])] for i in range(7)]
            assert [h[0] for h in heads]==['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],heads
            cells=[[l.cget('text') for l in labels(table.grid_slaves(row=2,column=i)[0])] for i in range(7)]
            assert cells[0]==['Read the manuscript','Email Carlos'],cells
            assert not any('Task from last week' in t for cell in cells for t in cell)
            bands=[table.grid_slaves(row=r,column=0)[0].cget('text') for r in (1,3,5,7)]
            assert bands==['Tasks done','Work progress','Brainstorming ideas','How did I feel overall that day'],bands
            band=lambda row,col:[l.cget('text') for l in labels(table.grid_slaves(row=row,column=col)[0])]
            assert band(4,0)==['15:00','Met Carlos.'],band(4,0)
            assert band(6,0)==['15:00','Try real light curves.'],band(6,0)
            overall=band(8,0)
            assert overall[0].startswith('A mixed day: sad and motivated.') and 'Pressure was' in overall[0],overall
            assert overall[1:]==['12:00','The referee report was harsh.'],overall
            assert band(8,1)==['–' if monday+timedelta(days=1)<=today else ''],'A day without check-ins has no summary'
            everything=[l.cget('text') for l in labels(weekly.body)]
            assert everything.index('How did I feel overall that day')<everything.index('Still open for next week'),'Open tasks come last'
            widths={table.grid_slaves(row=0,column=i)[0].winfo_width() for i in range(7)}
            assert max(widths)-min(widths)<=2,'Columns are equally wide'
            assert window.winfo_x()>=0 and window.winfo_x()+window.winfo_width()<=root.winfo_screenwidth()
            assert 'finished' in weekly.title.get() and str(weekly.next_button.cget('state'))=='disabled'
            everything=[l.cget('text') for l in labels(weekly.body)]
            assert '· Prepare the proposal' in everything,'Open tasks are listed for planning'
            # Ticking a task now puts it into today's column straight away.
            store.set_todo_done(store.todos()[0]['id']);app.todos_changed();settle()
            table=weekly.body.winfo_children()[0]
            cell=[l.cget('text') for l in labels(table.grid_slaves(row=2,column=today.weekday())[0])]
            assert 'Prepare the proposal' in cell,cell
            # A quick update typed in the bubble today is kept with today's feelings, under its summary.
            c.ask();root.update();c.choose('joy');c.pressure.set('1');c.update_box.insert('1.0','Feeling good about the draft.');c.save();root.update()
            c.dismiss();app.weekly.refresh();settle()
            table=weekly.body.winfo_children()[0]
            got=[l.cget('text') for l in labels(table.grid_slaves(row=8,column=today.weekday())[0])]
            assert got[-1]=='Feeling good about the draft.' and 'happy' in got[0],got
            # Clearing finished tasks from the to-do list does not empty the report.
            store.clear_done_todos();app.todos_changed();settle()
            assert weekly.report['total']==3 and store.todos()==[]
            # Other weeks.
            weekly.show(weekly.day-timedelta(days=7));settle()
            assert weekly.report['days'][0]['tasks']==['Task from last week'] and str(weekly.next_button.cget('state'))=='normal'
            weekly.show(date.today());settle()
            # Save as a table.
            for name in ('week.md','week.csv'):
                target=Path(tmp)/name;weekly.write(target)
                text=target.read_text(encoding='utf-8')
                assert 'Read the manuscript' in text and 'Monday' in text and 'Work progress' in text and 'Brainstorming ideas' in text and 'How did I feel overall that day' in text and 'Feeling good about the draft.' in text,text
            assert (Path(tmp)/'week.md').read_text(encoding='utf-8').count('| --- |')==1 or '--- |' in (Path(tmp)/'week.md').read_text(encoding='utf-8')
            # A narrower window re-wraps without errors.
            window.geometry(f'700x500+0+0');settle(.5)
            assert weekly.body.winfo_children()[0].grid_size()==(7,9)
            window.destroy()
            # Sunday evening: the day's summary bubble also offers the weekly report.
            for sunday in (False,True):
                c.week_ends_today=lambda sunday=sunday:sunday
                c.ask('summary');root.update()
                offered=[w for w in c.bubble.winfo_children()[0].winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='See my week']
                assert bool(offered)==sunday,(sunday,offered)
                if sunday:
                    offered[0].invoke();settle()
                    assert app.weekly.window.winfo_viewable() and c.bubble is None
                else:
                    c.dismiss();root.update()
            assert not errors,errors
            print('Weekly passed: seven day columns, tasks, work progress, ideas and a feeling summary for each day, open tasks for planning, live update, cleared tasks kept, other weeks, export, Sunday offer.')
        finally:app.quit()

if __name__=='__main__':main()
