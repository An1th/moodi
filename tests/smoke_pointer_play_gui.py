"""MOODI plays with the pointer like a little kid: waves when it comes close, giggles when it is
on the belly, and when it lingers nearby runs after it (turning round in 3D), leaps up and catches
it, then walks home. It gives up after a while, never plays during a pop-up, and can be switched off."""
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
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;ch=c.character
        seen=set();ys=[];shadows=[];results=[]
        def watch():
            if ch.action:seen.add(ch.action[0])
            if ch.walking and ch.running:seen.add('running')
            ys.append(root.winfo_y());shadows.append(ch.shadow)
        def until(test,what,seconds=12):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                root.update();watch()
                if test():return
                time.sleep(.01)
            raise AssertionError(f'Timeout waiting for {what}: state {c.state}, chasing {c.chasing}, action {ch.action}, '
                                 f'walking {ch.walking}, x {root.winfo_x()}')
        def wait(seconds):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();watch();time.sleep(.01)
        def pointer_at(X,Y):
            """Put the pointer at a point on the screen."""
            root.event_generate('<Motion>',warp=True,x=round(X-root.winfo_rootx()),y=round(Y-root.winfo_rooty()))
            root.update()
        real_end=c.end_chase
        def end_chase(caught,quiet=False):
            results.append((caught,quiet));real_end(caught,quiet)
        c.end_chase=end_chase
        try:
            until(lambda:c.state=='present' and ch.action is None and not ch.walking,'MOODI to arrive')
            assert app.settings['pointer_play'] is True
            labels=[c.menu.entrycget(i,'label') for i in range(c.menu.index('end')+1) if c.menu.type(i)!='separator']
            assert 'Play with the pointer (wave, tickles, catch)' in labels
            c.next_idle=c.next_kiss=time.monotonic()+9999
            size=ch.size;home=root.winfo_x();ground=root.winfo_y()
            sw=root.winfo_screenwidth()
            far=(home+size*6,ground-size*3)
            # 1. The pointer comes close: MOODI waves.
            pointer_at(*far);wait(.4)
            c.last_wave=0;seen.clear()
            pointer_at(home+size*1.35,ground+size*.45)
            until(lambda:'wave' in seen,'a wave hello')
            until(lambda:ch.action is None,'the wave to end')
            # 2. The pointer on the belly: one giggle for each touch, not an endless loop.
            plays=[];real_play=ch.play
            ch.play=lambda name,*a,**k:(plays.append(name),real_play(name,*a,**k))[1]
            pointer_at(home+size*.5,ground+size*.7)
            until(lambda:ch.action and ch.action[0]=='tickle','a tickle')
            assert root.winfo_x()==home and not c.chasing
            wait(3.5)
            assert plays.count('tickle')==1,f'One giggle while the pointer stays: {plays}'
            assert ch.action is None and not c.chasing and root.winfo_x()==home,'The giggles stop, and no game of catch'
            pointer_at(*far);wait(.6)
            pointer_at(home+size*.5,ground+size*.7)
            until(lambda:plays.count('tickle')==2,'a second giggle after moving off the belly and back')
            pointer_at(*far);until(lambda:ch.action is None,'the giggles to end',seconds=4)
            ch.play=real_play
            # 3. The pointer lingering nearby, up in the air: MOODI runs to it, turns round, leaps and catches it.
            c.last_game=0;seen.clear();ys.clear();shadows.clear();results.clear()
            target=(min(sw-size,home+size*2.2),ground-size*.55)
            pointer_at(*target)
            until(lambda:c.chasing,'the chase to start',seconds=4)
            until(lambda:results,'the game to end',seconds=12)
            assert results[0]==(True,False),f'Caught it: {results}'
            assert {'hop','turn','running','turnback','catch','caught'}<=seen,seen
            assert min(ys)<ground-size*.4,'A real leap: MOODI left the ground'
            assert False in shadows,'No shadow in the air'
            assert ch.shadow is True
            until(lambda:root.winfo_x()==home and ch.action is None and not ch.walking and c.chase_home is None,
                  'MOODI to walk home',seconds=12)
            assert root.winfo_y()==ground
            # 4. Not again straight away.
            assert time.monotonic()-c.last_game<c.game_rest
            pointer_at(*target);wait(2.2)
            assert not c.chasing,'A rest between games'
            # 5. The pointer runs the other way mid-chase: a full spin; then it gets away: a shrug, and home.
            pointer_at(*far);wait(.3)
            c.last_game=0;seen.clear();results.clear()
            pointer_at(min(sw-size,home+size*2.1),ground+size*.2)
            until(lambda:c.chasing and ch.walking and ch.direction==1,'running to the right',seconds=6)
            pointer_at(max(0,root.winfo_x()-size*1.2)+size*.5,ground+size*.2)
            until(lambda:ch.walking and ch.direction==-1,'running back the other way',seconds=6)
            assert 'turnback' in seen and 'turn' in seen
            pointer_at(root.winfo_rootx()+size*.5,ground-size*4)            # out of reach, high up
            until(lambda:results,'giving up',seconds=10)
            assert results[0]==(False,False),results
            until(lambda:'miss' in seen,'a shrug')
            until(lambda:root.winfo_x()==home and ch.action is None and not ch.walking,'MOODI home again',seconds=12)
            # 6. A pop-up stops the game where it is; MOODI walks home once the pop-up closes.
            pointer_at(*far);wait(.3)
            c.last_game=0;results.clear()
            pointer_at(min(sw-size,home+size*2.1),ground+size*.2)
            until(lambda:c.chasing and root.winfo_x()>home+size*.3,'a chase under way',seconds=6)
            pointer_at(*far)
            c.ask();root.update()
            until(lambda:results,'the game to stop for the pop-up',seconds=3)
            assert results[0]==(False,True) and c.go_home_after and root.winfo_y()==ground
            c.dismiss()
            until(lambda:root.winfo_x()==home and not ch.walking and ch.action is None,'home after the pop-up',seconds=12)
            # 7. The pointer right over MOODI's head: a game too, caught with a little jump in place.
            pointer_at(*far);wait(.3)
            c.last_game=0;results.clear()
            pointer_at(home+size*.5,ground+size*.25)
            until(lambda:results,'a game with the pointer on its head',seconds=8)
            assert results[0]==(True,False),results
            until(lambda:ch.action is None and not ch.walking and root.winfo_x()==home,'settled again',seconds=8)
            # 8. As high as MOODI can leap: still caught.
            pointer_at(*far);wait(.3)
            c.last_game=0;results.clear();ys.clear()
            pointer_at(home+size*1.6,ground-size*1.4)
            until(lambda:results,'a game up high',seconds=12)
            assert results[0]==(True,False),f'High up, still caught: {results}'
            assert min(ys)<ground-size*1.2
            until(lambda:root.winfo_x()==home and ch.action is None and not ch.walking,'home again',seconds=12)
            # 9. Resting: after its solid 30 seconds, the pointer lingering by wakes MOODI to play.
            pointer_at(*far);wait(.3)
            c.last_game=0;results.clear()
            c.rest('lie');until(lambda:ch.resting and ch.action is None,'lying down')
            pointer_at(home+size*1.8,ground-size*.3);wait(2.5)
            assert ch.resting and not c.chasing,'Not in the first 30 seconds of a rest'
            c.rest_since=time.monotonic()-31;c.wake_at=time.monotonic()+999
            until(lambda:c.chasing,'waking up to play',seconds=8)
            until(lambda:results,'that game to end',seconds=12)
            until(lambda:root.winfo_x()==home and ch.action is None and not ch.walking,'home after it',seconds=12)
            # 10. Switched off: no tickles and no games.
            app.play_var.set(False);app.toggle_pointer_play()
            assert store.settings()['pointer_play'] is False
            c.last_game=0;seen.clear()
            pointer_at(*far);wait(.6)
            pointer_at(home+size*.5,ground+size*.7);wait(1.2)
            assert 'tickle' not in seen
            pointer_at(*target);wait(2.2)
            assert not c.chasing
            assert not errors,errors
            print('Pointer play passed: a wave when the pointer comes close, one giggle per belly touch, catches on its head, up high and after a rest, a chase with 3D turns, '
                  'a leap off the ground to catch it, a hug, home again, a rest between games, a spin when it changes '
                  'direction, a shrug when it gets away, stops for a pop-up, and a switch in the menu.')
        finally:app.quit()

if __name__=='__main__':main()
