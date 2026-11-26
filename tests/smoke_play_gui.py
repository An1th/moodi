"""Dropping by between check-ins and playing on request. Real timing, temporary journal."""
from pathlib import Path
import os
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
        seen={'hearts':0,'running':False,'bubble':False,'x':[]}
        def until(predicate,timeout=14):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                root.update()
                seen['hearts']=max(seen['hearts'],len(c.hearts.active))
                seen['running']=seen['running'] or c.character.running
                seen['bubble']=seen['bubble'] or c.bubble is not None
                seen['x'].append(root.winfo_x())
                if predicate():return
                time.sleep(.01)
            raise AssertionError(f'Timeout: companion is {c.state}, visiting {c.visiting}')
        def tick():
            root.after_cancel(app.tick_id);app.tick();root.update()
        played=[];original=c.character.play
        def recording(name,*args,**kwargs):
            played.append(name);return original(name,*args,**kwargs)
        c.character.play=recording
        try:
            root.update()
            # 1. A visit is planned 20 to 30 minutes ahead and waits its turn.
            ahead=c.next_visit-time.monotonic()
            assert 20*60-5<=ahead<=30*60+5,ahead
            tick();assert c.state=='away' and not c.visit_due()
            c.next_visit=0;assert c.visit_due()
            app.visits_var.set(False);app.toggle_visits();c.next_visit=0
            assert not c.visit_due(),'Switched off in the menu'
            app.visits_var.set(True);app.toggle_visits();c.next_visit=0
            app.paused_var.set(True);app.toggle_pause();assert not c.visit_due(),'Paused means no visits either'
            app.paused_var.set(False);app.toggle_pause();c.next_visit=0
            app.schedule.reset(minutes=.5);assert not c.visit_due(),'A check-in that is about to happen comes first'
            app.schedule.reset()
            # 2. The real timer path: walk in, say a few words, walk off, with no question asked.
            c.words_ms=1500
            tick()
            assert c.state=='entering' and c.visiting and c.character.walking
            until(lambda:c.state=='present' and c.bubble_mode=='words')
            assert root.winfo_x()>=c.home_x()
            until(lambda:c.state=='away',timeout=20)
            assert not {'dance'}&set(played),played
            assert seen['bubble'],'A visit says something'
            assert min(seen['x'])<0,'Comes in from beyond the left edge'
            assert root.state()=='withdrawn' and not c.visiting
            assert c.next_visit-time.monotonic()>19*60,'The next visit is planned again'
            assert store.latest() is None and 3500<app.schedule.remaining()<=3600,'Check-ins are untouched'
            # 3. The frame is painted directly with its outline (no flicker), and correctly.
            if c.shape.display:
                assert c.shape.direct_paints>20,c.shape.direct_paints
                try:
                    from PIL import Image,ImageGrab
                    c.walk_duration_ms=0;c.ask();root.update();c.destroy_bubble();root.update()
                    c.character.play('jump',duration_ms=60000);c.character.action=('jump',time.monotonic()-30,60)
                    c.character.draw()                           # no root.update(): Tk has not painted this frame
                    c.shape.x11.XSync(c.shape.display,0)
                    size=c.character.size;x,y=root.winfo_x(),root.winfo_y()
                    shot=ImageGrab.grab(bbox=(x,y,x+size,y+size),xdisplay=os.environ.get('DISPLAY')).convert('RGB')
                    frame=Image.frombuffer('RGBA',(size,size),c.character.frame_pixels,'raw','BGRA',0,1)
                    got=shot.tobytes();want=frame.tobytes()
                    wrong=sum(1 for i in range(size*size) if want[i*4+3] and got[i*3:i*3+3]!=want[i*4:i*4+3])
                    assert wrong==0,f'{wrong} pixels differ from the frame'
                    c.character.cancel_action();c.walk_duration_ms=1700;c.leave();until(lambda:c.state=='away')
                    print('Direct painting matches the frame pixel for pixel.',flush=True)
                except (ImportError,OSError) as error:
                    print('Screen comparison skipped:',error,flush=True)
            # 4. Asked from the menu while away: come in, do it, leave.
            del played[:]
            c.perform(['jump']);assert c.state=='entering'
            until(lambda:c.state=='away')
            assert 'jump' in played and 'dance' not in played,played
            assert seen['running'],'Playing on request runs in'
            c.perform(['dance','jump','love']);until(lambda:c.state=='away',timeout=20)
            assert {'dance','jump','love'}<=set(played) and seen['hearts']>=3,'The whole show is still on the menu'
            # 5. Double-click while a check-in bubble is open: jump and hearts, bubble stays.
            c.ask();until(lambda:c.state=='present' and c.character.action is None)
            del played[:];seen['hearts']=0
            c.drag=(0,0,0,0);c.moved=False;c.drag_end(None);assert c.click_timer
            c.pet();assert c.click_timer is None,'A double-click is not a single click'
            until(lambda:played[:2]==['jump','love'] and c.character.action is None)
            assert seen['hearts']>=3 and c.state=='present' and c.bubble_mode=='checkin'
            c.dismiss();until(lambda:c.state=='away')
            # 6. A check-in asked for during a visit takes over.
            c.next_visit=0;tick();until(lambda:c.state=='present')
            assert c.visiting
            c.ask();assert not c.visiting and c.bubble_mode=='checkin'
            c.choose('calm');c.pressure.set('1');c.save()
            assert c.bubble_mode=='thanks' and store.latest()['mood']=='calm'
            until(lambda:c.state=='away')
            assert not errors,errors
            print('Play passed: timed visit with words, play from the menu (run in, dance, jump, hearts, run off), double-click, pause and switch, check-in priority.')
        finally:app.quit()

if __name__=='__main__':main()
