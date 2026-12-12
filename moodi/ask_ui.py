"""Ask MOODI: a small chat window that answers from your own journal and to-do list."""
from __future__ import annotations
import sqlite3
import tkinter as tk

from . import app as ui
from . import assistant

SUGGESTIONS = ('What is due this week?', 'What did I do yesterday?', 'How did I feel today?',
               "What's on my to-do list?")


class AskWindow:
    def __init__(self, app):
        self.app = app
        self.window = ui.popup(app.root, 'MOODI · Ask me', 520, 600)
        self.window.minsize(ui.pixels(self.window, 380), ui.pixels(self.window, 420))
        head = tk.Frame(self.window, bg=ui.BG, padx=20, pady=14)
        head.pack(fill='x')
        ui.label(head, 'Ask MOODI', size=18, bold=True).pack(anchor='w')
        ui.label(head, 'Ask about anything you told me: "Did I tell you about the telescope proposal?", '
                       '"When is the report due?", "What did I do on Monday?"', muted=True, wraplength=470,
                 justify='left').pack(anchor='w', pady=(6, 0))
        chips = tk.Frame(head, bg=ui.BG)
        chips.pack(fill='x', pady=(10, 0))
        for i, text in enumerate(SUGGESTIONS):
            tk.Button(chips, text=text, command=lambda text=text: self.ask(text), bg='#eee7f6', fg=ui.INK,
                      activebackground='#e1d6ed', relief='flat', bd=0, padx=8, pady=4, cursor='hand2',
                      font=(ui.FONT, 9)).grid(row=i // 2, column=i % 2, sticky='w', padx=(0, 6), pady=2)
        body = tk.Frame(self.window, bg=ui.BG, padx=20)
        body.pack(fill='both', expand=True)
        self.log = tk.Text(body, wrap='word', font=(ui.FONT, 10), bg=ui.CARD, fg=ui.INK, relief='flat', padx=12,
                           pady=10, highlightthickness=1, highlightbackground='#e3d9ee', cursor='arrow')
        bar = tk.Scrollbar(body, command=self.log.yview)
        self.log.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        self.log.pack(side='left', fill='both', expand=True)
        self.log.tag_configure('you', foreground=ui.PURPLE, font=(ui.FONT, 10, 'bold'), spacing1=10)
        self.log.tag_configure('moodi', font=(ui.FONT, 10, 'bold'), spacing1=4)
        self.log.tag_configure('line', lmargin1=14, lmargin2=26, spacing1=2)
        self.log.tag_configure('muted', foreground=ui.MUTED)
        self.log.configure(state='disabled')
        foot = tk.Frame(self.window, bg=ui.BG, padx=20, pady=12)
        foot.pack(fill='x')
        self.question = tk.StringVar()
        entry = tk.Entry(foot, textvariable=self.question, font=(ui.FONT, 11), bg='#ffffff', fg=ui.INK, relief='flat',
                         insertbackground=ui.INK, highlightthickness=1, highlightbackground='#d9cde8',
                         highlightcolor=ui.PURPLE)
        entry.pack(side='left', fill='x', expand=True, ipady=6)
        entry.bind('<Return>', lambda _: self.ask())
        ui.button(foot, 'Ask', self.ask, primary=True).pack(side='left', padx=(8, 0))
        self.entry = entry
        self.write('MOODI', 'Hello! Everything I know comes from your check-ins, notes and to-do list on this computer.')
        for question, result in app.questions[-5:]:     # questions already asked in the quick update box
            self.show(question, result)
        entry.focus_set()

    def write(self, who, text, lines=()):
        self.log.configure(state='normal')
        if self.log.index('end-1c') != '1.0':
            self.log.insert('end', '\n')
        self.log.insert('end', ('You: ' if who == 'You' else 'MOODI: ') + text, 'you' if who == 'You' else 'moodi')
        for line in lines:
            self.log.insert('end', '\n• ' + line, 'line')
        self.log.configure(state='disabled')
        self.log.see('end')

    def show(self, question, result):
        self.write('You', question)
        self.write('MOODI', result['headline'], result['lines'])

    def ask(self, text=None):
        question = (text if text is not None else self.question.get()).strip()
        if not question:
            return
        self.question.set('')
        if assistant.is_reminder_request(question):
            message = self.app.set_reminder(question)
            ok = message.startswith('Okay') or message.startswith('I put')
            result = {'headline': message, 'lines': [], 'found': int(ok)}
            self.show(question, result)
            self.app.companion.make_face('happy' if ok else 'confused', 3)
            return result
        try:
            result = assistant.answer(self.app.store, question)
        except (sqlite3.Error, OSError) as error:
            result = {'headline': f'I could not read your journal: {error}', 'lines': [], 'found': 0}
        self.show(question, result)
        self.app.companion.make_face('happy' if result['found'] else 'confused', 3)
        return result
