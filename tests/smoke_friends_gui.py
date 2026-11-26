"""Friends on the desktop: turn on, a friend's request, hi and hearts arriving and
answered, "send hi to Maya" in the quick update box, the Friends window, and the menu.

Runs against tests/fake_firebase.py, so no network is used."""
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi import friends
from moodi.app import App
from moodi.core import Store
from moodi.friends import FriendsClient
from tests.fake_firebase import FakeFirebase


def main():
    errors=[]
    server=FakeFirebase()
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/'ann').mkdir();(Path(tmp)/'maya').mkdir()
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        store=Store(Path(tmp)/'ann')
        # MOODI's own service, pointed at the fake server.
        real_init=friends.FriendsService.__init__
        def init(self,*args,**kwargs):
            kwargs['transport']=server.transport;kwargs['poll_seconds']=3600
            real_init(self,*args,**kwargs)
        friends.FriendsService.__init__=init
        try:
            app=App(root,store,start_prompt=False)
        finally:
            friends.FriendsService.__init__=real_init
        c=app.companion;service=app.friends
        maya=FriendsClient(Path(tmp)/'maya',server.transport)
        def until(predicate,timeout=15,what=''):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                root.update()
                if predicate():return
                time.sleep(.01)
            raise AssertionError(f'Timeout waiting for {what}: state {c.state}, bubble {c.bubble_mode}, mail {c.mail}, '
                                 f'status {getattr(app.friends_window,"status",None) and app.friends_window.status.get()}')
        def sync():
            service.next_sync=0;root.update()
        try:
            entries=journal_size(store)
            until(lambda:c.state=='present' and c.character.action is None,what='arrival')
            # 1. Friends start off: nothing is sent anywhere.
            assert not service.enabled and server.calls==[],'Friends stay quiet until turned on'
            c.fill_friends_menu()
            assert c.friends_menu.index('end')==0,'Only the Friends window entry while off'
            app.send_to_friend_named('hi','Maya',lambda text:None)
            # 2. Turn on in the Friends window.
            app.open_friends();w=app.friends_window
            until(lambda:w.window.winfo_viewable(),what='Friends window')
            w.name.set('');w.turn_on();assert 'Choose a name' in w.status.get()
            w.name.set('Ann');w.turn_on()
            until(lambda:service.enabled and 'Your code is' in w.status.get(),what='turning on')
            code=service.client.code
            assert friends.pretty_code(code) in w.status.get()
            w.copy_code();assert root.clipboard_get()==friends.pretty_code(code)
            # 3. Maya adds Ann; Ann's MOODI says so and offers Accept.
            maya.turn_on('Maya');maya.add(code)
            sync()
            until(lambda:c.bubble_mode=='words' and c.reply and c.reply['kind']=='request',what='request bubble')
            assert c.said[0]=='Maya wants to be friends with your MOODI.'
            assert [r['name'] for r in service.requests]==['Maya']
            until(lambda:'Friend requests' in texts(w.window),what='request in window')
            c.accept_friend()
            until(lambda:[f['name'] for f in service.client.known_friends()]==['Maya'] and not service.requests,
                  what='accepting')
            until(lambda:c.bubble is None and c.character.action is None and not c.mail,what='accept settles')
            # 4. Maya says hi: MOODI waves and offers to wave back.
            maya.send(service.client.state['uid'],'hi')
            sync()
            until(lambda:c.bubble_mode=='words' and c.reply and c.reply['kind']=='hi',what='hi bubble')
            assert c.said[0]=='Maya says hi!' and c.reply['uid']==maya.state['uid']
            c.answer_friend()
            until(lambda:any(m['kind']=='hi' for m in peek(server,maya)),what='wave back arrives')
            assert [(m['name'],m['kind']) for m in maya.sync()[0]]==[('Ann','hi')]
            until(lambda:c.bubble is None and c.character.action is None,what='settled after wave')
            # 5. Hearts from Maya while a check-in is open wait until it closes.
            c.ask();root.update();assert c.bubble_mode=='checkin'
            maya.send(service.client.state['uid'],'hearts')
            sync();until(lambda:c.mail,what='hearts queued')
            for _ in range(30):root.update();time.sleep(.01)
            assert c.bubble_mode=='checkin','A friend never interrupts a check-in'
            # 6. In the same pop-up: "send hearts to maya" goes to Maya and is not saved as a note.
            c.update_box.insert('1.0','send hearts to maya')
            c.save()
            until(lambda:c.status.get()=='Sent hearts to Maya.',what='quick update command')
            assert c.update_box.get('1.0','end').strip()=='' and c.bubble_mode=='checkin'
            assert [(m['name'],m['kind']) for m in maya.sync()[0]]==[('Ann','hearts')]
            assert journal_size(store)==entries,'No journal entry from a command'
            c.update_box.insert('1.0','send hi to Bob');c.save()
            until(lambda:'not in your friends' in c.status.get(),what='unknown friend')
            c.dismiss()
            until(lambda:c.bubble_mode=='words' and c.reply and c.reply['kind']=='hearts',what='hearts bubble after')
            assert c.said[0]=='Maya sent you hearts.'
            until(lambda:c.hearts.items if hasattr(c.hearts,'items') else True,what='hearts float')
            c.dismiss()
            # 7. The right-click menu lists Maya.
            c.fill_friends_menu()
            labels=[c.friends_menu.entrycget(i,'label') for i in range(c.friends_menu.index('end')+1)
                    if c.friends_menu.type(i)=='command']
            assert labels==['Friends and my friend code…','Say hi to Maya','Send hearts to Maya'],labels
            c.friends_menu.invoke(2)
            until(lambda:[m['kind'] for m in maya.sync()[0]]==['hi'],what='menu hi')
            # 8. The window: send, rename, add errors, remove.
            app.open_friends();w=app.friends_window
            until(lambda:'Maya' in texts(w.window),what='friend listed')
            w.send({'uid':maya.state['uid'],'name':'Maya'},'hearts')
            until(lambda:w.status.get()=='Sent hearts to Maya.',what='window send')
            w.code_entry.set('12');w.add();until(lambda:'six letters' in w.status.get(),what='bad code')
            w.name.set('Ann R');w.rename();until(lambda:'Ann R' in w.status.get(),what='rename')
            assert server.data['users'][service.client.state['uid']]['name']=='Ann R'
            # 9. No connection: a clear message, nothing breaks.
            server.offline=True
            w.send({'uid':maya.state['uid'],'name':'Maya'},'hi')
            until(lambda:'internet' in w.status.get(),what='offline message')
            sync();until(lambda:'internet' in service.error,what='offline sync')
            server.offline=False
            # Remove (skip the yes/no box).
            friends_ui=sys.modules['moodi.friends_ui']
            ask=friends_ui.messagebox.askyesno;friends_ui.messagebox.askyesno=lambda *a,**k:True
            try:
                w.remove({'uid':maya.state['uid'],'name':'Maya'})
                until(lambda:service.client.known_friends()==[] and 'removed' in w.status.get(),what='remove')
                w.turn_off();assert not service.enabled and 'Turn on friends' in texts(w.window)
            finally:
                friends_ui.messagebox.askyesno=ask
            calls=len(server.calls);sync()
            for _ in range(20):root.update();time.sleep(.01)
            assert len(server.calls)==calls,'Nothing is fetched while friends are off'
            # 10. Coming back on keeps the same code.
            w.name.set('Ann');w.turn_on()
            until(lambda:service.enabled and 'Your code is' in w.status.get(),what='back on')
            assert service.client.code==code
            if errors:raise AssertionError(errors[0])
        finally:
            if not app.closed:app.quit()
    print('friends smoke test passed')


def journal_size(store):
    return store.db.execute('select count(*) from entries').fetchone()[0]


def texts(widget):
    out=[]
    def walk(node):
        try:out.append(str(node.cget('text')))
        except Exception:pass
        for child in node.winfo_children():walk(child)
    walk(widget)
    return ' | '.join(out)


def peek(server,client):
    inbox=server.get(['inbox',client.state['uid']]) or {}
    return list(inbox.values())


if __name__=='__main__':
    main()
