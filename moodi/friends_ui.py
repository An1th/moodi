"""The Friends window: your friend code, adding friends, requests, and sending hi or hearts."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox

from . import app as ui
from .friends import pretty_code, clean_name, NAME_LIMIT


def small(parent, text, command, primary=False, pady=6):
    """A MOODI button with less height, for rows."""
    control = ui.button(parent, text, command, primary=primary)
    control.configure(pady=pady)
    return control


class FriendsWindow:
    def __init__(self, app):
        self.app = app
        self.service = app.friends
        self.window = ui.popup(app.root, 'MOODI · Friends', 500, 660)
        self.window.minsize(ui.pixels(self.window, 380), ui.pixels(self.window, 420))
        self.status = tk.StringVar()
        self.name = tk.StringVar(value=self.service.client.name)
        self.code_entry = tk.StringVar()
        self.busy = False
        head = tk.Frame(self.window, bg=ui.BG, padx=22, pady=16)
        head.pack(fill='x')
        ui.label(head, 'Friends', size=18, bold=True).pack(anchor='w')
        ui.label(head, 'Send a hi or hearts to a friend’s MOODI, and get them back.',
                 muted=True, wraplength=440, justify='left').pack(anchor='w', pady=(6, 0))
        self.scroll = ui.ScrollFrame(self.window)
        self.scroll.pack(fill='both', expand=True)
        self.body = tk.Frame(self.scroll.content, bg=ui.BG, padx=22)
        self.body.pack(fill='both', expand=True)
        self.build()

    # ---- layout ----
    def card(self, parent, title):
        card = tk.Frame(parent, bg=ui.CARD, padx=16, pady=14)
        card.pack(fill='x', pady=(0, 14))
        ui.label(card, title, size=11, bold=True).pack(anchor='w', pady=(0, 8))
        return card

    def build(self):
        for child in self.body.winfo_children():
            child.destroy()
        if self.service.enabled:
            self.build_on()
        else:
            self.build_off()
        ui.label(self.body, textvariable=self.status, muted=True, wraplength=440, justify='left').pack(anchor='w', pady=(0, 14))
        self.scroll.bind_children()

    def build_off(self):
        card = self.card(self.body, 'Turn on friends')
        ui.label(card, 'Your MOODI gets its own friend code. Share it, and friends who add it can '
                       'send you a hi or hearts. Their MOODI shows yours the same way.',
                 wraplength=420, justify='left').pack(anchor='w')
        ui.label(card, 'The name your friends will see', bold=True).pack(anchor='w', pady=(12, 0))
        entry = ttk.Entry(card, textvariable=self.name)
        entry.pack(fill='x', pady=(5, 10))
        entry.bind('<Return>', lambda _: self.turn_on())
        self.turn_on_button = ui.button(card, 'Turn on friends', self.turn_on, primary=True)
        self.turn_on_button.pack(fill='x')
        ui.label(card, 'Only this name, your friend code, the codes you add and the hi or hearts you send go to '
                       'the friends server. Your journal, feelings and notes never leave this computer.',
                 muted=True, size=9, wraplength=420, justify='left').pack(anchor='w', pady=(10, 0))

    def build_on(self):
        client = self.service.client
        card = self.card(self.body, 'Your friend code')
        row = tk.Frame(card, bg=ui.CARD)
        row.pack(fill='x')
        tk.Label(row, text=pretty_code(client.code), bg=ui.CARD, fg=ui.PURPLE,
                 font=(ui.FONT, 22, 'bold')).pack(side='left')
        ui.button(row, 'Copy', self.copy_code).pack(side='right')
        ui.label(card, 'Give this code to a friend who has MOODI.', muted=True, size=9).pack(anchor='w', pady=(4, 10))
        ui.label(card, 'Your name for friends', bold=True).pack(anchor='w')
        line = tk.Frame(card, bg=ui.CARD)
        line.pack(fill='x', pady=(5, 0))
        entry = ttk.Entry(line, textvariable=self.name)
        entry.pack(side='left', fill='x', expand=True)
        entry.bind('<Return>', lambda _: self.rename())
        small(line, 'Save', self.rename, pady=6).pack(side='right', padx=(6, 0))

        card = self.card(self.body, 'Add a friend')
        line = tk.Frame(card, bg=ui.CARD)
        line.pack(fill='x')
        entry = ttk.Entry(line, textvariable=self.code_entry)
        entry.pack(side='left', fill='x', expand=True)
        entry.bind('<Return>', lambda _: self.add())
        small(line, 'Add', self.add, primary=True, pady=6).pack(side='right', padx=(6, 0))
        ui.label(card, 'Type their six-letter code, like K7Q-3PX. They will be asked to accept.',
                 muted=True, size=9, wraplength=420, justify='left').pack(anchor='w', pady=(6, 0))

        self.lists = tk.Frame(self.body, bg=ui.BG)
        self.lists.pack(fill='x')
        self.fill_lists()

        ui.label(self.body, 'Tip: in the pop-up’s quick update box you can type “send hi to Maya” '
                            'or “send hearts to Maya” and press Enter.',
                 muted=True, size=9, wraplength=440, justify='left').pack(anchor='w', pady=(0, 10))
        tk.Button(self.body, text='Turn friends off', command=self.turn_off, bg=ui.BG, fg=ui.MUTED,
                  relief='flat', bd=0, font=(ui.FONT, 9), cursor='hand2').pack(anchor='w', pady=(0, 6))
        if self.service.error and not self.status.get():
            self.status.set(self.service.error)

    def fill_lists(self):
        for child in self.lists.winfo_children():
            child.destroy()
        requests = self.service.requests
        if requests:
            card = self.card(self.lists, 'Friend requests')
            for request in requests:
                row = tk.Frame(card, bg=ui.CARD)
                row.pack(fill='x', pady=3)
                ui.label(row, request['name']).pack(side='left')
                small(row, 'Decline', lambda r=request: self.decline(r), pady=4).pack(side='right')
                small(row, 'Accept', lambda r=request: self.accept(r), primary=True, pady=4).pack(side='right', padx=6)
        card = self.card(self.lists, 'Your friends')
        friends = self.service.client.known_friends()
        if not friends:
            ui.label(card, 'No friends yet. Share your code or add theirs.', muted=True).pack(anchor='w')
        for friend in friends:
            row = tk.Frame(card, bg=ui.CARD)
            row.pack(fill='x', pady=3)
            ui.label(row, friend['name']).pack(side='left')
            tk.Button(row, text='Remove', command=lambda f=friend: self.remove(f), bg=ui.CARD, fg=ui.MUTED,
                      relief='flat', bd=0, font=(ui.FONT, 8), cursor='hand2').pack(side='right')
            small(row, 'Hearts', lambda f=friend: self.send(f, 'hearts'), pady=4).pack(side='right', padx=4)
            small(row, 'Say hi', lambda f=friend: self.send(f, 'hi'), primary=True, pady=4).pack(side='right')
        self.scroll.bind_children()

    def refresh(self):
        if not self.window.winfo_exists():
            return
        if self.service.enabled and hasattr(self, 'lists') and self.lists.winfo_exists():
            self.fill_lists()
            if self.service.error:
                self.status.set(self.service.error)
        else:
            self.build()

    # ---- actions (the work runs on the friends thread) ----
    def call(self, task, done, waiting):
        if self.busy:
            return
        self.busy = True
        self.status.set(waiting)
        def finished(result):
            self.busy = False
            if self.window.winfo_exists():
                done(result)
        def failed(message):
            self.busy = False
            if self.window.winfo_exists():
                self.status.set(message)
        self.service.run(task, finished, failed)

    def turn_on(self):
        name = clean_name(self.name.get())
        if not name:
            self.status.set('Choose a name your friends will see.')
            return
        def done(code):
            self.status.set(f'Friends are on. Your code is {pretty_code(code)}.')
            self.service.next_sync = 0
            self.build()
        self.call(lambda: self.service.client.turn_on(name), done, 'Setting up your friend code…')

    def turn_off(self):
        if not messagebox.askyesno('Turn friends off?', 'MOODI will stop checking for hi and hearts. '
                                   'Your code and friends are kept for when you turn it on again.', parent=self.window):
            return
        self.service.client.turn_off()
        self.status.set('Friends are off.')
        self.build()

    def rename(self):
        name = clean_name(self.name.get())
        if not name:
            self.status.set('Choose a name your friends will see.')
            return
        self.call(lambda: self.service.client.turn_on(name), lambda _: self.status.set(f'Friends now see you as {name}.'),
                  'Saving your name…')

    def copy_code(self):
        self.window.clipboard_clear()
        self.window.clipboard_append(pretty_code(self.service.client.code))
        self.status.set('Your friend code is copied. Paste it in a message to your friend.')

    def add(self):
        code = self.code_entry.get()
        def done(result):
            name, accepted = result
            self.code_entry.set('')
            if accepted:
                self.status.set(f'You and {name} are friends now.')
            else:
                self.status.set(f'Request sent. {name}’s MOODI will ask them to accept.')
            self.service.next_sync = 0
            self.fill_lists()
        self.call(lambda: self.service.client.add(code), done, 'Looking for that code…')

    def accept(self, request):
        self.app.accept_friend(request['uid'], request['name'], report=self.status.set)

    def decline(self, request):
        def done(_):
            self.service.requests = [r for r in self.service.requests if r['uid'] != request['uid']]
            self.app.companion.mail = [m for m in self.app.companion.mail
                                       if not (m['kind'] == 'request' and m['uid'] == request['uid'])]
            self.status.set(f'Declined {request["name"]}.')
            self.fill_lists()
        self.call(lambda: self.service.client.decline(request['uid']), done, 'Declining…')

    def remove(self, friend):
        if not messagebox.askyesno('Remove friend?', f'Remove {friend["name"]}? You will both stop '
                                   'getting hi and hearts from each other.', parent=self.window):
            return
        self.call(lambda: self.service.client.remove(friend['uid']),
                  lambda _: (self.status.set(f'{friend["name"]} is removed.'), self.fill_lists()), 'Removing…')

    def send(self, friend, kind):
        self.app.send_to_friend(friend['uid'], friend['name'], kind, report=self.status.set)
