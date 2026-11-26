"""Clippy-style companion checks using a temporary journal and synthetic local events."""
from pathlib import Path
from types import SimpleNamespace
from datetime import date
import tempfile
import sys
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);app.companion.stay=False  # these tests check the walk-away behaviour
        c=app.companion
        c.walk_duration_ms=0
        try:
            root.update()
            assert c.state=='away'
            c.ask();root.update()
            assert not errors,errors
            assert root.overrideredirect()
            assert root.winfo_width()==c.character.size
            assert root.winfo_height()==c.character.size
            print('Native transparency:',c.shape.mode,'rectangles:',c.shape.rectangle_count,flush=True)
            if sys.platform.startswith('linux'):
                assert c.shape.mode=='x11 shaped'
                assert c.shape.rectangle_count>1
            c.ask();root.update()
            assert c.bubble.winfo_viewable()
            if c.shape.display:
                import ctypes
                from moodi.companion import Rectangle
                query=c.shape.ext.XShapeGetRectangles
                query.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int)]
                query.restype=ctypes.POINTER(Rectangle)
                count=ctypes.c_int();order=ctypes.c_int()
                native=query(c.shape.display,c.shape.native_windows()[-1],0,ctypes.byref(count),ctypes.byref(order))
                assert count.value>1,'The X server must confirm a non-rectangular window'
                c.shape.x11.XFree.argtypes=[ctypes.c_void_p]
                c.shape.x11.XFree(native)
            assert app.checkin is None
            # Every bubble button must fit its borderless window at the current DPI.
            def children(widget):
                for child in widget.winfo_children():
                    yield child;yield from children(child)
            for w in children(c.bubble):
                if isinstance(w,(tk.Button,ttk.Combobox)):
                    assert w.winfo_viewable()
                    assert w.winfo_rootx()>=c.bubble.winfo_rootx()
                    assert w.winfo_rooty()+w.winfo_height()<=c.bubble.winfo_rooty()+c.bubble.winfo_height()
            c.choose('joy');c.save()
            assert store.latest() is None,'Pressure must be explicitly chosen'
            c.pressure.set('2');c.intensity.set('4');c.save();root.update()
            assert store.latest()['mood']=='joy'
            assert store.latest()['pressure']==2
            assert store.latest()['intensity']==4
            assert c.bubble_mode=='thanks'
            c.dismiss();c.ask();root.update()
            c.choose('sleepy');c.pressure.set('0');c.save();root.update()
            assert store.latest()['pressure']==0,'Pressure 0 (none) must save from the bubble'
            c.dismiss();c.ask();root.update()
            c.choose('sadness');c.pressure.set('4');c.add_more();root.update()
            assert app.checkin.mood.get()=='sadness'
            assert app.checkin.pressure.get()==4
            assert c.bubble is None
            # Save the expanded form so no discard dialog is needed.
            app.checkin.fields['note'].insert('1.0','A fictional test note.')
            app.checkin.save();root.update()
            c.ask();root.update();c.destroy_bubble()
            x,y=root.winfo_x(),root.winfo_y()
            c.drag_start(SimpleNamespace(x_root=x+20,y_root=y+20))
            c.drag_motion(SimpleNamespace(x_root=x-80,y_root=y-80))
            c.drag_end(SimpleNamespace(x_root=x-80,y_root=y-80));root.update()
            assert root.winfo_x()!=x or root.winfo_y()!=y
            assert c.bubble is None,'Dragging must not open a bubble'
            c.ask();root.update()
            assert c.bubble.winfo_y()>=0
            c.snooze();assert 590<=app.schedule.remaining()<=600
            c.hide_temporarily();root.update();assert root.state()=='withdrawn'
            root.after_cancel(c.hidden_timer);c.hidden_timer=None;c.restore();root.update()
            assert root.winfo_viewable()
            c.ask();root.update()
            app.paused_var.set(True);app.toggle_pause();root.update()
            assert c.bubble is None and app.settings['paused']
            # A daily invitation must wait rather than replace an in-progress quick check-in.
            app.paused_var.set(False);app.toggle_pause()
            c.ask();c.choose('joy')
            store.save_settings({'summary_time':'00:00','last_summary_day':''});app.settings=store.settings()
            root.after_cancel(app.tick_id);app.tick();root.update()
            assert c.bubble_mode=='checkin' and c.chosen.get()=='joy'
            c.dismiss()
            root.after_cancel(app.tick_id);app.tick();root.update()
            assert c.bubble_mode=='summary' and app.journal is None
            c.see_day();root.update()
            assert app.journal.window.winfo_exists()
            assert not errors,errors
            print('Companion passed: shaped native window, quick save, explicit pressure, expanded notes, drag, bubble placement, snooze, hide/restore, pause.')
        finally:app.quit()

from tkinter import ttk
if __name__=='__main__':main()
