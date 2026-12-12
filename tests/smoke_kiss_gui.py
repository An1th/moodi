"""A flying kiss with hearts every two hours. It waits for a free moment (never in the middle of a
pop-up, a rest or a walk), can be switched off, rests while prompts are paused, and comes as a little
visit when MOODI is not staying on screen. Also in Play > Flying kiss."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store
from moodi.characters import ACTION_MS


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp));app=App(root,store,start_prompt=False);c=app.companion;ch=c.character
        c.walk_duration_ms=900                         # real gestures, so the hearts are timed with the kiss
        def settle(seconds=.25):
            end=time.monotonic()+seconds
            while time.monotonic()<end:root.update();time.sleep(.01)
        def until(test,what,seconds=8):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                root.update()
                if test():return
                time.sleep(.02)
            raise AssertionError(f'Timeout waiting for {what}: state {c.state}, action {ch.action}, bubble {c.bubble_mode}')
        hearts=[];real=c.send_hearts
        c.send_hearts=lambda count=6:(hearts.append(count),real(count))
        try:
            until(lambda:c.state=='present' and ch.action is None and not ch.walking,'MOODI to arrive')
            c.next_idle=time.monotonic()+999
            assert app.settings['flying_kisses'] is True
            assert c.next_kiss-time.monotonic()>2*60*60-60,'The first kiss comes two hours after MOODI starts'
            # 1. Two hours later, on a free moment: a flying kiss and hearts.
            c.next_kiss=0;app.companion.kiss_tick()
            assert ch.action and ch.action[0]=='kiss','The kiss is played'
            assert c.next_kiss-time.monotonic()>2*60*60-60,'and the next one is two hours away'
            until(lambda:hearts,'hearts with the kiss')
            assert hearts[-1]>=8,hearts
            until(lambda:ch.action is None,'the kiss to end',seconds=ACTION_MS['kiss']/1000+3)
            # 2. Never in the middle of a rest: it waits, and comes once MOODI is up.
            c.rest('lie');until(lambda:ch.resting and ch.action is None,'lying down')
            c.next_kiss=0;hearts.clear();c.kiss_tick();settle()
            assert ch.resting and not hearts and c.next_kiss==0,'No kiss while resting'
            c.wake();until(lambda:not ch.resting and ch.action is None,'getting up')
            c.kiss_tick();assert ch.action and ch.action[0]=='kiss'
            until(lambda:ch.action is None,'the kiss to end',seconds=5)
            # 3. Nor while a pop-up is open.
            c.ask();settle();c.next_kiss=0;c.kiss_tick();settle()
            assert c.bubble is not None and not (ch.action and ch.action[0]=='kiss') and c.next_kiss==0
            c.dismiss();until(lambda:c.bubble is None and ch.action is None,'the pop-up to close')
            # 4. Switched off from the menu, or prompts paused: no kiss, and the clock starts over.
            labels=[c.menu.entrycget(i,'label') for i in range(c.menu.index('end')+1) if c.menu.type(i)!='separator']
            assert 'Flying kisses every 2 hours' in labels,labels
            app.kisses_var.set(False);app.toggle_kisses()
            assert store.settings()['flying_kisses'] is False
            c.next_kiss=0;c.kiss_tick();settle()
            assert not (ch.action and ch.action[0]=='kiss') and c.next_kiss>time.monotonic()
            app.kisses_var.set(True);app.toggle_kisses()
            store.save_settings({'paused':True});app.settings=store.settings()
            c.next_kiss=0;c.kiss_tick();settle()
            assert not (ch.action and ch.action[0]=='kiss') and c.next_kiss>time.monotonic()
            store.save_settings({'paused':False});app.settings=store.settings()
            # 5. Play > Flying kiss.
            play=[c.menu.entrycget(i,'menu') for i in range(c.menu.index('end')+1)
                  if c.menu.type(i)=='cascade' and c.menu.entrycget(i,'label')=='Play'][0]
            play=root.nametowidget(play)
            assert 'Flying kiss' in [play.entrycget(i,'label') for i in range(play.index('end')+1) if play.type(i)!='separator']
            # 6. Not staying on screen: the kiss comes as a short visit with a few words.
            app.stay_var.set(False);app.toggle_stay()
            until(lambda:c.state=='away' and not ch.walking,'MOODI to walk away',seconds=15)
            c.next_kiss=0;hearts.clear();c.kiss_tick()
            until(lambda:c.bubble is not None and c.bubble_mode=='words','the kiss visit',seconds=15)
            assert c.said[0]=='Sending you a flying kiss!',c.said
            until(lambda:hearts,'hearts with the visit')
            assert not errors,errors
            print('Kiss passed: a flying kiss with hearts every two hours, waits for a free moment (not resting, no pop-up), '
                  'switch in the menu, quiet while paused, Play > Flying kiss, and a short visit when MOODI is away.')
        finally:app.quit()

if __name__=='__main__':main()
