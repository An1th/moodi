"""MOODI with the pointer, like a little kid: it waves when the pointer comes close and giggles
once when its belly is tickled. It no longer runs after the pointer (the game of catch was taken
out in 0.30), and standing or resting it always faces the right way round, never mirrored."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store
from moodi.characters import POSE_KEYS


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;ch=c.character
        seen=set()
        def watch():
            if ch.action:seen.add(ch.action[0])
            if ch.walking:seen.add('walking')
        def until(test,what,seconds=12):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                root.update();watch()
                if test():return
                time.sleep(.01)
            raise AssertionError(f'Timeout waiting for {what}: state {c.state}, action {ch.action}, walking {ch.walking}, errors {errors[:1]}')
        def wait(seconds):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();watch();time.sleep(.01)
        def pointer_at(X,Y):
            root.event_generate('<Motion>',warp=True,x=round(X-root.winfo_rootx()),y=round(Y-root.winfo_rooty()))
            root.update()
        try:
            # No check-in or evening summary pop-ups in the way (they depend on the clock).
            store.save_settings({'paused':True});app.settings=store.settings()
            until(lambda:c.state=='present' and ch.action is None and not ch.walking,'MOODI to arrive')
            if c.bubble is not None:c.dismiss()
            assert app.settings['pointer_play'] is True
            labels=[c.menu.entrycget(i,'label') for i in range(c.menu.index('end')+1) if c.menu.type(i)!='separator']
            assert 'Play with the pointer (wave, tickles)' in labels,labels
            assert not any('catch' in l.lower() for l in labels)
            c.next_idle=c.next_kiss=time.monotonic()+9999
            size=ch.size;home=root.winfo_x();ground=root.winfo_y()
            far=(home+size*6,ground-size*3)
            # 1. The pointer comes close: MOODI waves, and its eyes follow the pointer.
            pointer_at(*far);wait(.4)
            c.last_wave=0;seen.clear()
            pointer_at(home+size*1.35,ground+size*.45)
            until(lambda:'wave' in seen,'a wave hello')
            until(lambda:ch.action is None,'the wave to end')
            assert ch.gaze and ch.gaze[0]>0,'The eyes look towards the pointer'
            # 2. The pointer lingering beside MOODI, above it, or on it: MOODI stays where it is.
            seen.clear()
            for spot in ((home+size*2.2,ground-size*.5),(home+size*.5,ground+size*.25),(home+size*1.6,ground-size*1.2)):
                pointer_at(*spot);wait(2.5)
            assert root.winfo_x()==home and root.winfo_y()==ground and 'walking' not in seen,'No running after the pointer'
            # 3. The belly: one giggle for each touch, not an endless loop.
            pointer_at(*far);wait(.6)
            ch.show_face(None)
            plays=[];real_play=ch.play
            ch.play=lambda name,*a,**k:(plays.append(name),real_play(name,*a,**k))[1]
            pointer_at(home+size*.5,ground+size*.7)
            until(lambda:ch.action and ch.action[0]=='tickle','a tickle')
            wait(3.5)
            assert plays.count('tickle')==1,f'One giggle while the pointer stays: {plays}'
            assert ch.action is None and root.winfo_x()==home,'The giggles stop'
            pointer_at(*far);wait(.6)
            pointer_at(home+size*.5,ground+size*.7)
            until(lambda:plays.count('tickle')==2,'a second giggle after moving off the belly and back')
            pointer_at(*far);until(lambda:ch.action is None,'the giggles to end',seconds=4)
            ch.play=real_play
            # 4. Never mirrored when standing or resting: even if something left it facing left,
            #    MOODI turns the right way round as soon as it stands still.
            ch.direction=-1;ch.frame_key=None
            until(lambda:ch.direction==1,'facing the right way again',seconds=2)
            c.rest('lie');until(lambda:ch.resting and ch.action is None,'lying down')
            p=dict(zip(POSE_KEYS,ch.pose()))
            assert p['direction']==1 and p['lie']==1,p
            c.wake();until(lambda:not ch.resting and ch.action is None,'getting up')
            # 5. Walking away and back again leaves MOODI facing the right way too.
            c.hide_temporarily();until(lambda:c.state=='away','walking off',seconds=20)
            root.after_cancel(c.hidden_timer);c.hidden_timer=None;c.restore()
            until(lambda:c.state=='present' and not ch.walking and ch.action is None,'coming back',seconds=20)
            c.dismiss();until(lambda:c.bubble is None and ch.action is None and not ch.walking,'settled',seconds=20)
            assert ch.direction==1
            # 6. Switched off: no tickles.
            app.play_var.set(False);app.toggle_pointer_play()
            assert store.settings()['pointer_play'] is False
            seen.clear();pointer_at(*far);wait(.6)
            pointer_at(root.winfo_x()+size*.5,root.winfo_y()+size*.7);wait(1.2)
            assert 'tickle' not in seen
            assert not errors,errors
            print('Pointer play passed: a wave when the pointer comes close, eyes on the pointer, no running after it, '
                  'one giggle per belly touch, never mirrored when standing or resting, and a switch in the menu.')
        finally:app.quit()

if __name__=='__main__':main()
