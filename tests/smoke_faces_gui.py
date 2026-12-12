"""Faces and rests on the desktop: the Faces menu, a face for each chosen feeling and for
friends, being picked up, a shy smile when the pointer rests on MOODI, meditating on a
mat and napping on a floating cloud, and waking up again."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store
from moodi.characters import POSE_KEYS, FACES, FACE_NAMES, MOOD_FACE
from moodi.companion import WORDS_FACE, IDLE_FACES


def main():
    errors=[]
    assert set(WORDS_FACE.values())<=set(FACES) and set(IDLE_FACES)<=set(FACES)
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;ch=c.character
        def until(predicate,timeout=10,what=''):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                root.update()
                if predicate():return
                time.sleep(.01)
            raise AssertionError(f'Timeout waiting for {what}: state {c.state}, bubble {c.bubble_mode}, '
                                 f'action {ch.action}, face {ch.current_face()}, resting {ch.resting}')
        def pose():
            return dict(zip(POSE_KEYS,ch.pose()))
        def pointer(x,y):
            root.event_generate('<Motion>',warp=True,x=x,y=y);root.update()
        try:
            until(lambda:c.state=='present' and ch.action is None,what='arrival')
            size=ch.size
            pointer(size*4,-size*2)
            c.next_idle=time.monotonic()+3600                   # no idle surprises during the test
            # 1. Play > Faces lists all 25, and each one shows that face for a while.
            play=c.menu.nametowidget(c.menu.entrycget(c.menu.index('Play'),'menu'))
            faces=play.nametowidget(play.entrycget(play.index('Faces'),'menu'))
            labels=[faces.entrycget(i,'label') for i in range(faces.index('end')+1)]
            assert labels==[FACE_NAMES[name] for name in FACES] and len(labels)==25,labels
            seen=set()
            for i,name in enumerate(FACES):
                faces.invoke(i)
                until(lambda:pose()['face']==name,what=name)
                seen.add(ch.frame_key)
            assert len(seen)==25,'Every face is a different picture'
            ch.expression=(ch.expression[0],ch.expression[1],time.monotonic()+.2)
            until(lambda:ch.current_face() is None and pose()['face']=='',what='face clears by itself')
            # 2. Choosing a feeling in the check-in shows the matching face.
            c.ask();until(lambda:c.bubble_mode=='checkin',what='check-in')
            for mood,face in MOOD_FACE.items():
                c.choose(mood)
                assert ch.current_face()==face,(mood,ch.current_face())
            c.dismiss();until(lambda:c.bubble is None,what='bubble closes')
            ch.show_face(None)
            # 3. Picked up: surprised. Put down: happy.
            x,y=root.winfo_rootx()+size//2,root.winfo_rooty()+size//2
            c.drag_start(type('E',(),{'x_root':x,'y_root':y})())
            c.drag_motion(type('E',(),{'x_root':x+40,'y_root':y})())
            assert ch.current_face()=='surprised'
            c.drag_end(type('E',(),{'x_root':x+40,'y_root':y})())
            assert ch.current_face()=='happy'
            c.reset_position();ch.show_face(None);root.update()
            # 4. The pointer resting on MOODI: a shy smile after a moment.
            c.last_shy=0
            pointer(size//2,int(size*.45))
            until(lambda:ch.current_face()=='shy',what='shy smile',timeout=6)
            pointer(size*4,-size*2);ch.show_face(None)
            # 5. Meditate from the menu: sits down on a mat, stays, and stands up when woken.
            play.invoke(play.index('Meditate'))
            until(lambda:ch.resting and ch.rest_kind=='meditate',what='meditating')
            p=pose();assert p['sit']==1 and p['face']=='meditate',p
            assert any(r[1]>size*.85 for r in ch.mask_rects),'The mat is part of the window outline'
            for _ in range(30):root.update();time.sleep(.01)
            assert ch.resting,'Meditation lasts a while'
            c.click()
            until(lambda:not ch.lying() and ch.action is None and pose()['sit']==0,what='stands up')
            # 6. A nap on a cloud: the cloud floats up with MOODI on it.
            play.invoke(play.index('Nap on a cloud'))
            until(lambda:ch.resting and ch.rest_kind=='cloud',what='cloud nap')
            p=pose();assert p['cloud']==1 and p['lie']==1 and p['float']>0,p
            rects=ch.mask_rects
            assert max(r[0]+r[2] for r in rects)<size and min(r[1] for r in rects)>0,'Nothing cut off'
            # Choosing another rest while resting: gets up first, then sits down.
            play.invoke(play.index('Meditate'))
            until(lambda:ch.resting and ch.rest_kind=='meditate',what='from cloud to mat')
            # A rest lasts a solid 30 seconds: the pointer passing by does not wake MOODI before then.
            pointer(size//2,size//2)
            end=time.monotonic()+1.2
            while time.monotonic()<end:root.update();time.sleep(.03)
            assert ch.resting and ch.rest_kind=='meditate','The pointer must not end a rest in its first 30 seconds'
            assert c.wake_at-c.rest_since>=30,'A rest is planned for 30 seconds or more'
            # After that, the pointer coming close wakes MOODI, as with the old nap.
            c.rest_since=time.monotonic()-31
            until(lambda:not ch.lying() and ch.action is None,what='wakes when the pointer comes close')
            pointer(size*4,-size*2)
            # 7. Idle life can rest in each of the three ways.
            for kind in ('lie','cloud','meditate'):
                c.rest(kind);until(lambda:ch.resting and ch.rest_kind==kind,what=kind)
                c.wake();until(lambda:not ch.lying() and ch.action is None,what=f'up from {kind}')
            # 8. A friend's hearts: in love. A friend request: hopeful.
            c.friend_message('Maya','hearts','u1')
            until(lambda:c.bubble_mode=='words' and ch.current_face()=='in_love',what='in love')
            c.dismiss();until(lambda:c.bubble is None,what='closes')
            c.friend_requests([{'uid':'u2','name':'Sam'}])
            until(lambda:c.bubble_mode=='words' and ch.current_face()=='hopeful',what='hopeful')
            c.dismiss();until(lambda:c.bubble is None,what='closes')
            # 9. A note with a worried face (for example an update that did not work).
            c.note('The update did not work.','Your journal is safe.',face='worried')
            until(lambda:c.bubble_mode=='words' and ch.current_face()=='worried',what='worried')
            if errors:raise AssertionError(errors[0])
        finally:
            if not app.closed:app.quit()
    print('Faces passed: 25 faces from the menu, all different, a face for each feeling, picked up and put down, '
          'shy when the pointer rests, meditating and a cloud nap (fit the window, wake up), friends and notes.')


if __name__=='__main__':
    main()
