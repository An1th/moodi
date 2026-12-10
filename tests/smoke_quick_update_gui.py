"""The small text box in the check-in bubble: type a quick update and save it with the moment."""
from pathlib import Path
import ctypes
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store


def press_keys(display_name,keysyms):
    """Real key presses through the X server (XTest), as a keyboard would send them."""
    try:
        x11=ctypes.CDLL('libX11.so.6');xtst=ctypes.CDLL('libXtst.so.6')
    except OSError:
        return False
    x11.XOpenDisplay.restype=ctypes.c_void_p;x11.XOpenDisplay.argtypes=[ctypes.c_char_p]
    x11.XKeysymToKeycode.argtypes=[ctypes.c_void_p,ctypes.c_ulong];x11.XKeysymToKeycode.restype=ctypes.c_ubyte
    x11.XFlush.argtypes=[ctypes.c_void_p];x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
    xtst.XTestFakeKeyEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
    display=x11.XOpenDisplay(display_name)
    if not display:return False
    for keysym in keysyms:
        code=x11.XKeysymToKeycode(display,keysym)
        xtst.XTestFakeKeyEvent(display,code,1,0);xtst.XTestFakeKeyEvent(display,code,0,0)
    x11.XFlush(display);x11.XCloseDisplay(display)
    return True


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;app.companion.stay=False  # these tests check the walk-away behaviour
        c.walk_duration_ms=0
        def settle(seconds=.25):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        try:
            c.ask();root.update()
            box=c.update_box
            assert box and box.winfo_viewable(),'The bubble must show the quick-update box'
            assert box.winfo_rooty()+box.winfo_height()<=c.bubble.winfo_rooty()+c.bubble.winfo_height()
            assert c.bubble.winfo_y()>=0,'The taller bubble must still fit on screen'
            # Showing the bubble must not take the keyboard; clicking in the box does.
            assert root.focus_get() is not box and c.bubble.overrideredirect()
            box.event_generate('<Button-1>',x=5,y=5);settle()
            assert c.bubble_typing and c.bubble.winfo_viewable() and box.focus_get() is box
            if sys.platform.startswith('linux'):
                assert not c.bubble.overrideredirect(),'On Linux the bubble must become a normal window to be typed in'
            if sys.platform.startswith('linux') and press_keys(None,[ord(ch) for ch in 'done']):
                settle()
                assert box.get('1.0','end').strip()=='done','Real key presses must reach the box: '+repr(box.get('1.0','end'))
                print('Typed with real key presses into the bubble.',flush=True)
                box.delete('1.0','end')
            # Enter without a feeling keeps the words and explains what is missing.
            box.insert('1.0','Finished the first draft of chapter 2.')
            box.event_generate('<Return>');root.update()
            assert store.latest() is None and 'feeling' in c.status.get()
            assert box.get('1.0','end').strip()=='Finished the first draft of chapter 2.'
            # Closing the bubble keeps the unsaved words for next time.
            c.dismiss();c.ask();root.update()
            assert c.update_box.get('1.0','end').strip()=='Finished the first draft of chapter 2.'
            # Shift+Enter adds a line; Enter saves the update with the moment.
            c.type_in_bubble();settle(.1)
            c.update_box.mark_set('insert','end-1c')
            c.update_box.event_generate('<Shift-Return>');c.update_box.insert('insert','Two pages to go.')
            c.choose('joy');c.pressure.set('2')
            c.update_box.event_generate('<Return>');root.update()
            latest=store.latest()
            # MOODI sorts the words (0.25): the finished draft is work progress, the rest a note.
            assert latest['mood']=='joy' and latest['progress']=='Finished the first draft of chapter 2.',dict(latest)
            assert latest['note']=='Two pages to go.',latest['note']
            assert c.bubble_mode=='noted' and c.draft=='' and c.update_box is None
            assert 'work progress' in c.filed and 'a note' in c.filed,c.filed
            # No words: saved as before.
            c.dismiss();c.ask();root.update()
            assert c.update_box.get('1.0','end').strip()==''
            c.choose('calm');c.pressure.set('1');c.save();root.update()
            assert store.latest()['note']=='' and c.bubble_mode=='thanks'
            # "Add more…" carries the words into the full form.
            c.dismiss();c.ask();root.update()
            c.update_box.insert('1.0','Stuck on the references.')
            c.choose('anxiety');c.pressure.set('4');c.add_more();root.update()
            assert app.checkin.fields['note'].get('1.0','end').strip()=='Stuck on the references.'
            assert c.draft==''
            app.checkin.save();root.update()
            assert store.latest()['note']=='Stuck on the references.' and store.latest()['mood']=='anxiety'
            assert not errors,errors
            print('Quick update passed: box in the bubble, no stolen focus, Enter saves, Shift+Enter new line, draft kept, carried into the full form.')
        finally:app.quit()

if __name__=='__main__':main()
