"""MOODI stays on screen: arrives by itself, keeps living there (watches the pointer,
rests, waves), the pop-up minimises and comes back, and kind words appear in place."""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store
from moodi.characters import POSE_KEYS
import moodi.companion as companion_module


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion
        ch=c.character
        def until(predicate,timeout=10,what=''):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                root.update()
                if predicate():return
                time.sleep(.01)
            raise AssertionError(f'Timeout waiting for {what}: state {c.state}, bubble {c.bubble_mode}, action {ch.action}')
        def pointer(x,y):
            root.event_generate('<Motion>',warp=True,x=x,y=y);root.update()
            time.sleep(.3);root.update()
        def tick():
            root.after_cancel(app.tick_id);app.tick();root.update()
        try:
            assert c.stay and store.settings()['stay_on_screen'] is True,'Stays on screen by default'
            # 1. With nothing to ask, MOODI still walks in and stays.
            until(lambda:c.state=='present' and ch.action is None,what='arrival')
            assert c.bubble is None and root.winfo_viewable() and root.winfo_x()==c.home_x()
            size=ch.size
            # 2. The eyes follow the pointer: left, right, above, below.
            pointer(-size*1.5,size//2);left=ch.gaze
            pointer(size*3,size//2);right=ch.gaze
            pointer(size//2,-size);above=ch.gaze
            pointer(size//2,size*2);below=ch.gaze
            assert left[0]<0<right[0],(left,right)
            assert above[1]<0<below[1],(above,below)
            assert dict(zip(POSE_KEYS,ch.pose()))['look_y']>0,'Looking down at the pointer below'
            # 3. Check-in, then minimise: the pop-up hides, a small icon shows, nothing typed is lost.
            c.ask();root.update()
            assert c.bubble_mode=='checkin' and c.bubble.winfo_viewable()
            assert c.minimize_button.winfo_viewable()
            c.choose('calm');c.pressure.set('2');c.update_box.insert('1.0','Writing the methods section.')
            c.minimize();root.update()
            assert c.minimized and not c.bubble.winfo_viewable()
            assert c.chip is not None and c.chip.window.winfo_x()>=c.root.winfo_x()
            cx,cy=c.chip_position();assert (c.chip.window.winfo_x(),c.chip.window.winfo_y())==(cx,cy)
            # The schedule does not ask again while a check-in is minimised.
            app.schedule.next_due=0;tick();assert c.bubble_mode=='checkin' and c.minimized
            # Dragging MOODI takes the icon along.
            x,y=root.winfo_x(),root.winfo_y()
            c.drag_start(SimpleNamespace(x_root=x+10,y_root=y+10));c.drag_motion(SimpleNamespace(x_root=x+130,y_root=y-40))
            c.drag_end(SimpleNamespace(x_root=x+130,y_root=y-40));root.update()
            assert (c.chip.window.winfo_x(),c.chip.window.winfo_y())==c.chip_position()
            # Clicking the icon brings the pop-up back exactly as it was.
            c.chip.event_generate('<ButtonRelease-1>',x=3,y=3);root.update()
            assert not c.minimized and c.bubble.winfo_viewable()
            assert c.chosen.get()=='calm' and c.pressure.get()=='2'
            assert c.update_box.get('1.0','end').strip()=='Writing the methods section.'
            # Clicking MOODI also brings back a minimised pop-up.
            c.minimize();root.update();c.click();root.update()
            assert c.bubble.winfo_viewable() and not c.minimized
            # 4. Saving: thank-you, then MOODI stays.
            c.save();assert store.latest()['note']=='Writing the methods section.'
            until(lambda:c.bubble is None and ch.action is None,what='thank-you to finish')
            assert c.state=='present' and root.winfo_viewable()
            # 5. Resting: lies down, sleeps, wakes when the pointer comes close.
            pointer(size*4,-size*2)
            c.rest();until(lambda:ch.resting and ch.action is None,what='lying down')
            assert dict(zip(POSE_KEYS,ch.pose()))['lie']==1
            pointer(size//2,size//2)
            for _ in range(10):root.update();time.sleep(.05)
            assert ch.resting,'A rest lasts a solid 30 seconds before the pointer can wake MOODI'
            c.rest_since=time.monotonic()-31
            until(lambda:not ch.resting and ch.action is None,what='getting up')
            # A rest also ends by itself.
            pointer(size*4,-size*2)
            c.rest();until(lambda:ch.resting,what='lying down again');c.wake_at=time.monotonic()
            until(lambda:not ch.resting and ch.action is None,what='waking on time')
            # 6. Idle life: when the time comes, MOODI does something by itself.
            seen=set()
            for _ in range(8):
                c.next_idle=0;root.update();time.sleep(.2);root.update()
                if ch.action:seen.add(ch.action[0])
                if ch.resting:seen.add('rest')
                c.wake();until(lambda:ch.action is None and not ch.resting,what='idle action to end')
            assert seen,'Idle actions happen'
            # The pointer returning near MOODI earns a wave.
            c.pointer_far=True;c.last_wave=0;pointer(size//2,size//2)
            assert ch.action and ch.action[0]=='wave',ch.action
            until(lambda:ch.action is None,what='wave to end')
            # 7. Kind words appear where MOODI stands (no walking in or out).
            pointer(size*4,-size*2)
            c.rest();until(lambda:ch.resting,what='resting before a visit')
            c.next_visit=0;app.schedule.reset();tick()
            until(lambda:c.bubble_mode=='words',what='kind words')
            assert c.state=='present' and not ch.resting
            c.words_over();root.update()
            assert c.bubble is None and c.state=='present'
            # 8. Closing pop-ups keeps MOODI; "Walk away for 10 minutes" still walks away and comes back.
            c.ask();root.update();c.dismiss();root.update();assert c.state=='present'
            c.hide_temporarily();until(lambda:c.state=='away',what='walking away')
            assert c.hidden_timer and root.state()=='withdrawn'
            root.after_cancel(c.hidden_timer);c.hidden_timer=None;c.restore()
            until(lambda:c.state=='present' and c.bubble_mode=='checkin',what='coming back')
            c.dismiss();root.update()
            # 9. The menu switch: off walks away and stays away between visits; on comes back.
            app.stay_var.set(False);app.toggle_stay();assert store.settings()['stay_on_screen'] is False
            until(lambda:c.state=='away',what='leaving when switched off')
            app.stay_var.set(True);app.toggle_stay()
            until(lambda:c.state=='present' and ch.action is None,what='arriving when switched on')
            # 10. The Windows layout of the pop-up has the minimise button too.
            real=companion_module.sys
            companion_module.sys=SimpleNamespace(platform='win32')
            try:
                c.ask();root.update()
            finally:
                companion_module.sys=real
            assert c.minimize_button.winfo_viewable();c.minimize();root.update();assert c.minimized
            c.restore_bubble();root.update();c.dismiss();root.update()
            assert not errors,errors
            print('Stay passed: arrives with nothing to ask, eyes follow the pointer, minimise and restore (icon, click, drag), '
                  'stays after saving, rests and wakes, idle actions, wave hello, kind words in place, walk-away option, menu switch, Windows layout.')
        finally:app.quit()

if __name__=='__main__':main()
