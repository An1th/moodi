"""Tk desktop interface. Only the Python standard library is required."""
from __future__ import annotations
from datetime import datetime, date
from pathlib import Path
import json
import math
import os
import time
import re
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from .core import Store, Schedule, MOODS, daily_summary, week_title, weekly_markdown, WEEK_SECTIONS
from datetime import timedelta
from .characters import Character
from .insights import fingerprint, reflection_markdown

BG = '#f7f3fb'
CARD = '#ffffff'
INK = '#352d48'
MUTED = '#7b6c8e'
PURPLE = '#796098'
FONT = 'Segoe UI'            # replaced at start by choose_font() with a font this computer has
FONT_CHOICES = ('Segoe UI', 'Inter', 'Noto Sans', 'Cantarell', 'Ubuntu', 'Open Sans', 'Roboto', 'DejaVu Sans',
                'Liberation Sans', 'Nimbus Sans', 'Nimbus Sans L', 'FreeSans', 'Arial', 'Verdana', 'Bitstream Vera Sans',
                'Luxi Sans', 'Lucida', 'LucidaSans', 'Helvetica', 'Latin Modern Sans')
TYPEWRITER = ('fixed', 'courier', 'mono', 'typewriter', 'terminal', 'clean', 'console')


def choose_font(root):
    """Pick a normal, proportional sans-serif font that this computer actually has.

    Tk quietly swaps a font it cannot find for a typewriter-style one, which is how
    MOODI looked on Linux (Segoe UI is a Windows font). MOODI_FONT overrides the choice."""
    import os, sys
    from tkinter import font as tkfont
    def usable(family):
        try:
            actual = tkfont.Font(root=root, family=family, size=10).actual('family').lower()
        except tk.TclError:
            return False
        return not any(word in actual for word in TYPEWRITER)
    try:
        installed = {name.lower(): name for name in tkfont.families(root)}
    except tk.TclError:
        installed = {}
    wanted = os.environ.get('MOODI_FONT', '').strip()
    chosen = None
    for family in ([wanted] if wanted else []) + list(FONT_CHOICES):
        if family.lower() in installed and usable(installed[family.lower()]):
            chosen = installed[family.lower()]
            break
    if chosen is None:
        for name in ('TkDefaultFont', 'TkTextFont'):       # whatever Tk itself uses for menus and text
            try:
                family = tkfont.nametofont(name, root=root).actual('family')
            except (tk.TclError, TypeError):
                continue
            if usable(family):
                chosen = family
                break
    if chosen is None:
        chosen = next((installed[name] for name in sorted(installed) if usable(installed[name])
                       and not name.startswith('@') and 'symbol' not in name and 'dingbat' not in name), FONT)
    for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont', 'TkCaptionFont', 'TkTooltipFont'):
        try:                                               # lists, menus and fields that set no font of their own
            tkfont.nametofont(name, root=root).configure(family=chosen)
        except (tk.TclError, TypeError):
            pass
    for module in list(sys.modules.values()):              # modules that already copied the name
        if getattr(module, '__name__', '').startswith('moodi.') and hasattr(module, 'FONT'):
            module.FONT = chosen
    return chosen


def pixels(widget, value):
    """Scale pixel geometry alongside Tk's point-sized fonts on HiDPI screens."""
    return round(value * float(widget.tk.call('tk', 'scaling')) / (96 / 72))


def label(parent, text='', *, muted=False, size=10, bold=False, **kwargs):
    if 'wraplength' in kwargs:
        kwargs['wraplength'] = pixels(parent, kwargs['wraplength'])
    return tk.Label(parent, text=text, bg=parent.cget('background'), fg=MUTED if muted else INK,
                    font=(FONT, size, 'bold' if bold else 'normal'), **kwargs)


def button(parent, text, command, primary=False, **kwargs):
    return tk.Button(parent, text=text, command=command,
                     bg=PURPLE if primary else '#eee7f6', fg='white' if primary else INK,
                     activebackground='#655080' if primary else '#e1d6ed',
                     activeforeground='white' if primary else INK,
                     relief='flat', bd=0, padx=14, pady=10, cursor='hand2',
                     font=(FONT, 10, 'bold' if primary else 'normal'), **kwargs)


def popup(parent, title, width, height):
    window = tk.Toplevel(parent)
    window.title(title)
    window.configure(bg=BG)
    width = min(pixels(window, width), window.winfo_screenwidth() - 60)
    height = min(pixels(window, height), window.winfo_screenheight() - 80)
    window.geometry(f'{width}x{height}+{max(0,(window.winfo_screenwidth()-width)//2)}+{max(0,(window.winfo_screenheight()-height)//2)}')
    window.minsize(min(width, pixels(window, 580)), min(height, pixels(window, 480)))
    return window


class ScrollFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        bar = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.content = tk.Frame(self.canvas, bg=BG)
        item = self.canvas.create_window((0,0), window=self.content, anchor='nw')
        self.content.bind('<Configure>', lambda _: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(item, width=e.width))
        # Scroll only when the pointer is within this frame; do not bind globally.
        def scroll(event):
            units = (-1 if event.num == 4 else 1) if getattr(event, 'num', None) in (4,5) else (-1 if event.delta > 0 else 1)
            self.canvas.yview_scroll(units * 3, 'units')
            return 'break'
        self._scroll = scroll
        self.content.bind('<Map>', lambda _: self.bind_children())

    def bind_children(self):
        def walk(widget):
            if isinstance(widget, tk.Text):
                return
            for event in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
                widget.bind(event, self._scroll)
            for child in widget.winfo_children():
                walk(child)
        walk(self)


class TodoList(tk.Frame):
    """The to-do list: tick a task when it is done, add new ones underneath.

    Used twice: inside the check-in bubble (full=False: no remove buttons, and
    the tasks scroll once they are taller than max_height) and in its own
    window. Both show the same tasks and stay in step."""
    def __init__(self, parent, app, *, limit=None, full=True, max_height=None, on_type=None, on_layout=None, width=230):
        super().__init__(parent, bg=CARD)
        self.app = app
        self.limit = limit
        self.full = full
        self.max_height = max_height
        self.on_layout = on_layout
        self.on_type = on_type
        self.width = pixels(self, width)
        self.vars = []
        self.editing = None            # the id of the task being edited, if any
        self.count = tk.StringVar()
        self.message = tk.StringVar()
        self.new_task = tk.StringVar()
        head = tk.Frame(self, bg=CARD)
        head.pack(fill='x')
        label(head, 'To-do', size=11, bold=True).pack(side='left')
        label(head, textvariable=self.count, muted=True, size=8).pack(side='right')
        if max_height:
            # Every task is listed. If the list grows taller than the room there is,
            # it scrolls (mouse wheel or the bar) instead of being cut short.
            area = tk.Frame(self, bg=CARD)
            area.pack(fill='x', pady=(6, 4))
            self.viewport = tk.Canvas(area, bg=CARD, highlightthickness=0, height=1, width=self.width)
            self.bar = ttk.Scrollbar(area, orient='vertical', command=self.viewport.yview)
            self.viewport.configure(yscrollcommand=self.bar.set)
            self.viewport.pack(side='left', fill='x', expand=True)
            self.rows = tk.Frame(self.viewport, bg=CARD)
            self.viewport.create_window((0, 0), window=self.rows, anchor='nw')
        else:
            self.viewport = None
            self.rows = tk.Frame(self, bg=CARD)
            self.rows.pack(fill='x', pady=(6, 4))
        adder = tk.Frame(self, bg=CARD)
        adder.pack(fill='x')
        self.entry = tk.Entry(adder, textvariable=self.new_task, font=(FONT, 10), bg='#f8f5fc', fg=INK, relief='flat',
                              insertbackground=INK, highlightthickness=1, highlightbackground='#d9cde8',
                              highlightcolor=PURPLE)
        self.entry.pack(side='left', fill='x', expand=True, ipady=5)
        self.entry.bind('<Return>', lambda _: (self.add(), 'break')[1])
        if on_type:
            # Inside the bubble the keyboard has to be asked for (see Companion.type_in_bubble).
            self.entry.bind('<Button-1>', lambda _: self.after(1, lambda: on_type(self.entry)), add='+')
        tk.Button(adder, text='Add', command=self.add, bg='#eee7f6', fg=INK, activebackground='#e1d6ed', relief='flat',
                  bd=0, padx=10, pady=5, cursor='hand2', font=(FONT, 9)).pack(side='left', padx=(6, 0))
        label(self, textvariable=self.message, muted=True, size=8, wraplength=width, justify='left').pack(anchor='w', pady=(4, 0))
        foot = tk.Frame(self, bg=CARD)
        foot.pack(fill='x', pady=(2, 0))
        link = dict(bg=CARD, fg=PURPLE, activebackground=CARD, relief='flat', bd=0, cursor='hand2', font=(FONT, 9), padx=0,
                    highlightthickness=0)
        if full:
            tk.Button(foot, text='Clear finished tasks', command=self.clear, **link).pack(side='left')
        else:
            tk.Button(foot, text='Open the full list', command=app.open_todos, **link).pack(side='left')
        app.todo_views.append(self)
        self.refresh()

    def guarded(self, action):
        try:
            action()
            return True
        except (ValueError, sqlite3.Error, OSError) as error:
            self.message.set(str(error))
            return False

    def refresh(self):
        for child in self.rows.winfo_children():
            child.destroy()
        self.vars = []
        try:
            tasks = self.app.store.todos()
        except (sqlite3.Error, OSError) as error:
            self.message.set(str(error))
            return
        waiting = sum(1 for task in tasks if not task['done'])
        self.count.set(f'{waiting} to do · {len(tasks) - waiting} done today' if tasks else '')
        shown = tasks if self.limit is None else tasks[:self.limit]
        if not tasks:
            label(self.rows, 'Nothing on the list yet.\nAdd your first task below.', muted=True, size=9,
                  justify='left').pack(anchor='w', pady=6)
        from .assistant import describe_due, is_overdue
        today = datetime.now().astimezone().date()
        for task in shown:
            if task['id'] == self.editing:
                self.edit_row(task)
                continue
            row = tk.Frame(self.rows, bg=CARD)
            row.pack(fill='x')
            ticked = tk.BooleanVar(value=task['done'])
            self.vars.append(ticked)
            due = task.get('due')
            late = due and not task['done'] and is_overdue(due)
            status = task.get('status') if not task['done'] else None
            text = task['text'] + (f"\n    due {describe_due(due)}" + (f' · {status}' if status else '')
                                   if due and not task['done'] else '')
            tk.Checkbutton(row, text=text, variable=ticked, anchor='w', justify='left',
                           wraplength=self.width - pixels(self, 84 if self.full else 66), bg=CARD, activebackground=CARD,
                           selectcolor='#ffffff', fg=MUTED if task['done'] else '#b4474f' if late else INK,
                           activeforeground=INK, highlightthickness=0, bd=0,
                           font=(FONT, 10, 'overstrike') if task['done'] else (FONT, 10), cursor='hand2', pady=3,
                           command=lambda task=task, ticked=ticked: self.tick(task['id'], ticked.get())
                           ).pack(side='left', fill='x', expand=True)
            if self.full:
                tk.Button(row, text='×', command=lambda task=task: self.remove(task['id']), bg=CARD, fg=MUTED,
                          activebackground=CARD, relief='flat', bd=0, highlightthickness=0, font=(FONT, 12),
                          cursor='hand2').pack(side='right')
            if not task['done']:
                tk.Button(row, text='Edit', command=lambda task=task: self.start_edit(task['id']), bg=CARD, fg=PURPLE,
                          activebackground=CARD, activeforeground=INK, relief='flat', bd=0, highlightthickness=0,
                          font=(FONT, 8), cursor='hand2', padx=2).pack(side='right')
        if len(shown) < len(tasks):
            label(self.rows, f'+ {len(tasks) - len(shown)} more in the full list', muted=True, size=9).pack(anchor='w', pady=(3, 0))
        if self.viewport:
            self.fit_viewport()
        if self.on_layout:
            self.after_idle(self.on_layout)

    def fit_viewport(self):
        """Make the task area as tall as its tasks, up to max_height; beyond that it scrolls."""
        self.rows.update_idletasks()
        height = self.rows.winfo_reqheight()
        width = max(self.width, self.rows.winfo_reqwidth())
        self.viewport.configure(height=max(1, min(height, self.max_height)), width=width, scrollregion=(0, 0, width, height))
        self.scrolling = height > self.max_height
        if self.scrolling:
            self.bar.pack(side='right', fill='y')
        else:
            self.bar.pack_forget()
            self.viewport.yview_moveto(0)
        def wheel(event):
            if self.scrolling:
                up = event.num == 4 if getattr(event, 'num', None) in (4, 5) else event.delta > 0
                self.viewport.yview_scroll(-2 if up else 2, 'units')
            return 'break'
        for widget in [self.viewport, self.rows] + self.rows.winfo_children() + [
                child for row in self.rows.winfo_children() for child in row.winfo_children()]:
            for event in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
                widget.bind(event, wheel)

    def start_edit(self, todo_id):
        """Edit a task in place: its words and its deadline."""
        self.message.set('')
        self.editing = todo_id
        self.refresh()

    def edit_row(self, task):
        from .assistant import parse_due, fmt_clock
        box = tk.Frame(self.rows, bg='#f4eff9', padx=6, pady=6)
        box.pack(fill='x', pady=3)
        self.edit_text = tk.StringVar(value=task['text'])
        due = task.get('due')
        day, clock = parse_due(due)
        self.edit_due = tk.StringVar(value=(day.strftime('%d %b %Y').lstrip('0') + (f' {fmt_clock(clock)}' if clock else ''))
                                     if day else '')
        field = dict(font=(FONT, 10), bg='#ffffff', fg=INK, relief='flat', insertbackground=INK, highlightthickness=1,
                     highlightbackground='#d9cde8', highlightcolor=PURPLE)
        words = tk.Entry(box, textvariable=self.edit_text, **field)
        words.pack(fill='x', ipady=4)
        line = tk.Frame(box, bg='#f4eff9')
        line.pack(fill='x', pady=(5, 0))
        label(line, 'Due', size=9, muted=True).pack(side='left')
        when = tk.Entry(line, textvariable=self.edit_due, width=16, **field)
        when.pack(side='left', fill='x', expand=True, padx=(6, 0), ipady=3)
        buttons = tk.Frame(box, bg='#f4eff9')
        buttons.pack(fill='x', pady=(6, 0))
        small = dict(relief='flat', bd=0, padx=10, pady=4, cursor='hand2', font=(FONT, 9), highlightthickness=0)
        tk.Button(buttons, text='Save', command=self.save_edit, bg=PURPLE, fg='white', activebackground='#655080',
                  activeforeground='white', **small).pack(side='left')
        tk.Button(buttons, text='Cancel', command=self.cancel_edit, bg='#eee7f6', fg=INK, activebackground='#e1d6ed',
                  **small).pack(side='left', padx=(6, 0))
        label(box, 'For example Friday, tomorrow at 5 pm, 15 Dec 10:30 am. Leave empty for no deadline.', size=8, muted=True,
              wraplength=self.width - pixels(self, 30), justify='left').pack(anchor='w', pady=(4, 0))
        for widget in (words, when):
            widget.bind('<Return>', lambda _: (self.save_edit(), 'break')[1])
            widget.bind('<Escape>', lambda _: (self.cancel_edit(), 'break')[1])
            if self.on_type:
                widget.bind('<Button-1>', lambda _, w=widget: self.after(1, lambda: self.on_type(w)), add='+')
        self.edit_entry = words
        if not self.on_type:
            words.focus_set()
            words.icursor('end')

    def cancel_edit(self):
        self.editing = None
        self.refresh()

    def save_edit(self):
        from .assistant import find_due
        todo_id = self.editing
        typed = self.edit_due.get().strip()
        due = None
        if typed:
            try:
                due = date.fromisoformat(typed)
            except ValueError:
                due, _ = find_due(typed)
            if due is None:
                self.message.set('I could not read that date. Try Friday, tomorrow at 5 pm, 15 Dec or 2026-12-15.')
                return
        if self.guarded(lambda: self.app.store.update_todo(todo_id, self.edit_text.get(), due)):
            self.editing = None
            self.app.todos_changed()

    def tick(self, todo_id, done):
        self.message.set('')
        if self.guarded(lambda: self.app.store.set_todo_done(todo_id, done)):
            self.app.todos_changed(ticked=done)

    def add(self):
        self.message.set('')
        if not self.new_task.get().strip():
            self.message.set('Write the task first.')
            return
        from .assistant import find_due, is_reminder_request
        if is_reminder_request(self.new_task.get()):
            # "Submit the poster at 6 pm, remind me in 30 minutes"
            message = self.app.set_reminder(self.new_task.get())
            if message.startswith('Okay') or message.startswith('I put'):
                self.new_task.set('')
            self.message.set(message)
            return
        due, _ = find_due(self.new_task.get())                  # "Submit the report by Friday at 5 pm" gets a deadline
        if self.guarded(lambda: self.app.store.add_todo(self.new_task.get(), due=due)):
            self.new_task.set('')
            self.app.todos_changed()

    def remove(self, todo_id):
        if self.guarded(lambda: self.app.store.delete_todo(todo_id)):
            self.app.todos_changed()

    def clear(self):
        if self.guarded(self.app.store.clear_done_todos):
            self.app.todos_changed()


class WeeklyReport:
    """A table of the week, Monday to Sunday, one column per day: the tasks finished,
    then work progress, brainstorming ideas, and a summary of how the day felt.
    Underneath are the tasks still open, for planning the next week."""
    def __init__(self, app):
        self.app = app
        self.window = popup(app.root, 'MOODI · Weekly report', 1180, 680)
        self.window.minsize(pixels(self.window, 640), pixels(self.window, 420))
        self.day = date.today()
        self.report = None
        self.title = tk.StringVar()
        self.status = tk.StringVar()
        head = tk.Frame(self.window, bg=BG, padx=22, pady=16)
        head.pack(fill='x')
        label(head, 'Your week', size=20, bold=True).pack(anchor='w')
        label(head, textvariable=self.title, muted=True, size=11).pack(anchor='w', pady=(4, 10))
        bar = tk.Frame(head, bg=BG)
        bar.pack(fill='x')
        button(bar, '‹ Previous week', lambda: self.show(self.day - timedelta(days=7))).pack(side='left')
        button(bar, 'This week', lambda: self.show(date.today())).pack(side='left', padx=6)
        self.next_button = button(bar, 'Next week ›', lambda: self.show(self.day + timedelta(days=7)))
        self.next_button.pack(side='left')
        button(bar, 'Save as a file…', self.export, primary=True).pack(side='right')
        label(bar, textvariable=self.status, muted=True, size=9).pack(side='right', padx=10)
        self.scroll = ScrollFrame(self.window)
        self.scroll.pack(fill='both', expand=True)
        self.body = tk.Frame(self.scroll.content, bg=BG, padx=22)
        self.body.pack(fill='both', expand=True)
        self.width = 0
        self.resize_timer = None
        self.window.bind('<Configure>', self.resized, add='+')
        self.window.update_idletasks()
        self.show(self.day)

    def resized(self, event):
        """Re-wrap the task text when the window gets wider or narrower."""
        if event.widget is not self.window or abs(event.width - self.width) < 24:
            return
        if self.resize_timer:
            self.window.after_cancel(self.resize_timer)
        self.resize_timer = self.window.after(150, self.refresh)

    def show(self, day):
        self.day = day
        self.status.set('')
        self.refresh()

    def refresh(self):
        self.resize_timer = None
        if not self.window.winfo_exists():
            return
        try:
            report = self.report = self.app.store.week_report(self.day.isoformat())
        except (sqlite3.Error, OSError, ValueError) as error:
            self.status.set(str(error))
            return
        done = report['total']
        self.title.set(f"{week_title(report)} · {done} task{'' if done == 1 else 's'} finished")
        this_week = report['start'] <= date.today().isoformat() <= report['end']
        self.next_button.configure(state='disabled' if this_week else 'normal')
        for child in self.body.winfo_children():
            child.destroy()
        self.width = max(self.window.winfo_width(), pixels(self.window, 640))
        column = max(pixels(self.window, 70), (self.width - pixels(self.window, 90)) // 7)
        table = tk.Frame(self.body, bg='#d9cde8')
        table.pack(fill='x')
        today = date.today().isoformat()
        for index, entry in enumerate(report['days']):
            when = date.fromisoformat(entry['day'])
            is_today = entry['day'] == today
            later = entry['day'] > today
            top = tk.Frame(table, bg=PURPLE if is_today else '#eee7f6', padx=8, pady=7)
            top.grid(row=0, column=index, sticky='nsew', padx=(1, 1 if index == 6 else 0), pady=(1, 0))
            ink = 'white' if is_today else INK
            tk.Label(top, text=when.strftime('%A'), bg=top.cget('bg'), fg=ink, font=(FONT, 10, 'bold'), anchor='w').pack(fill='x')
            count = len(entry['tasks'])
            note = f"{when.day} {when.strftime('%b')} · " + ('today · ' if is_today else '') + (f'{count} done' if count else 'nothing yet' if is_today else '')
            tk.Label(top, text=note.rstrip(' ·'), bg=top.cget('bg'), fg=ink if is_today else MUTED, font=(FONT, 8), anchor='w').pack(fill='x')
            table.columnconfigure(index, weight=1, uniform='day', minsize=column)
        wrap = column - pixels(self.window, 18)
        # One band of the table per kind of thing: tasks, then what was written at the check-ins.
        for band, (key, name) in enumerate((('tasks', 'Tasks done'),) + WEEK_SECTIONS):
            row = 1 + band*2
            tk.Label(table, text=name, bg='#f4eff9', fg=PURPLE, font=(FONT, 9, 'bold'), anchor='w', padx=8, pady=4
                     ).grid(row=row, column=0, columnspan=7, sticky='nsew', padx=1, pady=(1, 0))
            for index, entry in enumerate(report['days']):
                later = entry['day'] > today
                cell = tk.Frame(table, bg=CARD if not later else '#faf8fc', padx=8, pady=8)
                cell.grid(row=row + 1, column=index, sticky='nsew', padx=(1, 1 if index == 6 else 0), pady=(1, 1 if band == 3 else 0))
                items = [{'head': '', 'text': text} for text in entry['tasks']] if key == 'tasks' else entry[key]
                for item in items:
                    if item['head']:
                        tk.Label(cell, text=item['head'], bg=cell.cget('bg'), fg=MUTED, font=(FONT, 8, 'bold'), anchor='nw',
                                 justify='left', wraplength=wrap).pack(fill='x', anchor='w')
                    if item['text']:
                        tk.Label(cell, text=item['text'], bg=cell.cget('bg'), fg=INK, font=(FONT, 10), anchor='nw',
                                 justify='left', wraplength=wrap).pack(fill='x', anchor='w')
                    tk.Frame(cell, bg=cell.cget('bg'), height=pixels(self.window, 6)).pack()
                if not items:
                    tk.Label(cell, text='' if later else '–', bg=cell.cget('bg'), fg=MUTED, font=(FONT, 10), anchor='w').pack(fill='x')
            table.rowconfigure(row + 1, minsize=pixels(self.window, 110 if key == 'tasks' else 60))
        plan = tk.Frame(self.body, bg=CARD, padx=16, pady=14)
        plan.pack(fill='x', pady=18)
        label(plan, 'Still open for next week', size=12, bold=True).pack(anchor='w')
        if report['open']:
            for text in report['open']:
                label(plan, '· ' + text, size=10, wraplength=1000, justify='left').pack(anchor='w', pady=(5, 0))
        else:
            label(plan, 'Nothing left open. Add tasks in the to-do list to plan the week ahead.', muted=True, size=10).pack(anchor='w', pady=(5, 0))
        button(plan, 'Open the to-do list', self.app.open_todos).pack(anchor='w', pady=(12, 0))
        self.scroll.bind_children()

    def export(self):
        if not self.report:
            return
        path = filedialog.asksaveasfilename(parent=self.window, title='Save weekly report', defaultextension='.md',
                                            initialfile=f"moodi-week-{self.report['start']}.md",
                                            filetypes=[('Markdown table', '*.md'), ('Spreadsheet (CSV)', '*.csv')])
        if path:
            self.write(path)

    def write(self, path):
        report = self.report
        try:
            if str(path).lower().endswith('.csv'):
                import csv, io
                out = io.StringIO()
                sheet = csv.writer(out)
                sheet.writerow([date.fromisoformat(d['day']).strftime('%A %d %b') for d in report['days']])
                sheet.writerow(['Tasks done'])
                for index in range(max((len(d['tasks']) for d in report['days']), default=0)):
                    sheet.writerow([d['tasks'][index] if index < len(d['tasks']) else '' for d in report['days']])
                for key, name in WEEK_SECTIONS:
                    sheet.writerow([]);sheet.writerow([name])
                    for index in range(max((len(d[key]) for d in report['days']), default=0)):
                        sheet.writerow([((d[key][index]['head'] + ': ' if d[key][index]['head'] else '') + d[key][index]['text'])
                                        if index < len(d[key]) else '' for d in report['days']])
                content = out.getvalue()
            else:
                content = weekly_markdown(report)
            Path(path).write_text(content, encoding='utf-8')
            self.status.set(f'Saved {Path(path).name}')
        except OSError as error:
            messagebox.showerror('Could not save', str(error), parent=self.window)


class CheckIn:
    def __init__(self, app, focus_idea=False):
        self.app = app
        self.window = popup(app.root, 'MOODI · A moment for you', 720, 740)
        self.window.protocol('WM_DELETE_WINDOW', self.skip)
        self.window.bind('<Control-Return>', lambda _: self.save())
        self.initializing = True
        self.mood = tk.StringVar(value='')
        self.intensity = tk.IntVar(value=3)
        self.pressure = tk.IntVar(value=3)
        self.topic = tk.StringVar()
        self.status = tk.StringVar(value='Choose a feeling. Everything else can be brief.')
        bottom = tk.Frame(self.window, bg=BG, padx=22, pady=14)
        bottom.pack(side='bottom', fill='x')
        label(bottom, textvariable=self.status, muted=True, wraplength=650, anchor='w').pack(fill='x', pady=(0,10))
        button(bottom, 'Save check-in', self.save, primary=True).pack(side='right')
        button(bottom, 'Snooze 10 min', self.snooze).pack(side='left')
        button(bottom, 'Skip this time', self.skip).pack(side='left', padx=8)
        scroll = ScrollFrame(self.window)
        scroll.pack(fill='both', expand=True)
        body = tk.Frame(scroll.content, bg=BG, padx=24, pady=18)
        body.pack(fill='both', expand=True)
        head = tk.Frame(body, bg=BG)
        head.pack(fill='x')
        self.character = Character(head, 'calm', size=pixels(head, 115), bg=BG)
        self.character.pack(side='right')
        label(head, 'How are you feeling?', size=22, bold=True).pack(anchor='w', pady=(15,8))
        label(head, 'No perfect answer needed. Just your moment.', muted=True).pack(anchor='w')
        choices = tk.Frame(body, bg=BG)
        choices.pack(fill='x', pady=(8,14))
        for i, (key, (feeling, name, color)) in enumerate(MOODS.items()):
            tk.Radiobutton(choices, text=f'{name}\n{feeling}', variable=self.mood, value=key,
                           indicatoron=False, command=self.change_mood, bg=CARD,
                           selectcolor=color, activebackground=color, fg=INK, relief='flat',
                           font=(FONT, 10), padx=6, pady=9, bd=1, highlightthickness=0,
                           cursor='hand2').grid(row=i//4, column=i%4, sticky='nsew', padx=3, pady=3)
        for i in range(4):
            choices.columnconfigure(i, weight=1, uniform='moods')
        scores = tk.Frame(body, bg=BG)
        scores.pack(fill='x')
        for name, var, caption, low in [('Feeling intensity', self.intensity, '1 mild · 5 strong', 1),
                                        ('Mental / work pressure', self.pressure, '0 none · 5 very high', 0)]:
            box = tk.Frame(scores, bg=BG)
            box.pack(side='left', fill='x', expand=True, padx=(0,15))
            label(box, name, bold=True).pack(anchor='w')
            tk.Scale(box, from_=low, to=5, orient='horizontal', variable=var, resolution=1,
                     bg=BG, fg=INK, highlightthickness=0, troughcolor='#e6dcef', bd=0).pack(fill='x')
            label(box, caption, muted=True, size=9).pack(anchor='w')
        label(body, 'Project or issue (optional)', bold=True).pack(anchor='w', pady=(16,7))
        topics = sorted({e['topic'] for d in app.store.days()[:30] for e in app.store.entries(d) if e['topic']})
        ttk.Combobox(body, textvariable=self.topic, values=topics).pack(fill='x')
        self.notebook = ttk.Notebook(body)
        self.notebook.pack(fill='both', expand=True, pady=(16,0))
        feelings_tab = tk.Frame(self.notebook, bg=CARD, padx=14, pady=12)
        ideas_tab = tk.Frame(self.notebook, bg=CARD, padx=14, pady=12)
        self.notebook.add(feelings_tab, text=' Feelings & context ')
        self.notebook.add(ideas_tab, text=' Ideas & work ')
        self.fields = {}
        for parent, key, title, hint, height in (
            (feelings_tab, 'note', 'What is behind this feeling?', 'An issue, a small win, a deadline, or just your general mood.', 7),
            (ideas_tab, 'idea', 'Brainstorming ideas', 'A new thought, question, or possibility worth keeping.', 4),
            (ideas_tab, 'progress', 'Work progress / next step', 'What moved forward? What is blocked? What comes next?', 4),
        ):
            label(parent, title, bold=True).pack(anchor='w', pady=(0,4))
            label(parent, hint, muted=True, size=9, wraplength=560).pack(anchor='w', pady=(0,6))
            frame = tk.Frame(parent, bg=CARD)
            frame.pack(fill='both', expand=True, pady=(0,10))
            text = tk.Text(frame, height=height, wrap='word', font=(FONT, 11), relief='flat',
                           bg='#f8f5fc', fg=INK, insertbackground=INK, padx=10, pady=9, undo=True)
            bar = ttk.Scrollbar(frame, orient='vertical', command=text.yview)
            text.configure(yscrollcommand=bar.set)
            bar.pack(side='right',fill='y'); text.pack(fill='both',expand=True)
            self.fields[key] = text
        if focus_idea:
            self.notebook.select(ideas_tab)
            self.fields['idea'].focus_set()
        scroll.bind_children()
        self.window.attributes('-topmost', True)
        self.window.after(6000, self.release_topmost)
        self.initializing = False

    def release_topmost(self):
        if self.window.winfo_exists():
            self.window.attributes('-topmost', False)

    def change_mood(self):
        self.character.set_mood(self.mood.get())
        self.app.character.set_mood(self.mood.get())
        self.status.set(f'{MOODS[self.mood.get()][1]} is here with you. Add as much or as little as you like.')

    def dirty(self):
        return bool(self.mood.get() or self.topic.get().strip() or self.intensity.get()!=3 or self.pressure.get()!=3 or
                    any(w.get('1.0','end-1c').strip() for w in self.fields.values()))

    def close(self):
        self.window.destroy()
        self.app.checkin = None
        self.app.refresh()
        self.app.companion.step_back()

    def discard_ok(self):
        return not self.dirty() or messagebox.askyesno('Leave without saving?',
            'This check-in has unsaved changes. Discard them?', parent=self.window)

    def skip(self):
        if self.discard_ok():
            self.app.schedule.reset()
            self.close()

    def snooze(self):
        if self.discard_ok():
            self.app.schedule.reset(minutes=10)
            self.close()
            self.app.message.set('A little space. I’ll ask again in 10 minutes.')

    def save(self):
        try:
            self.app.store.add(mood=self.mood.get(), intensity=self.intensity.get(), pressure=self.pressure.get(),
                               topic=self.topic.get(), **{k:w.get('1.0','end-1c') for k,w in self.fields.items()})
        except (ValueError, sqlite3.Error, OSError) as error:
            self.status.set(str(error))
            return
        self.app.schedule.reset()
        self.app.companion.plan_visit()
        self.close()
        self.app.message.set('Your moment is saved. Thanks for checking in.')


class App:
    def __init__(self, root, store, *, start_prompt=True):
        self.root = root
        self.store = store
        self.settings = store.settings()
        self.schedule = Schedule(self.settings['interval_minutes'])
        self.checkin = None
        self.journal = None
        self.settings_window = None
        self.todo_window = None
        self.weekly = None
        self.friends = None
        self.friends_window = None
        self.ask_window = None
        self.questions = []            # questions asked in the quick update box, shown again in Ask MOODI
        self.update_info = None        # a newer MOODI on GitHub: {'version', 'notes'}
        self.updating = False
        self.update_timer = None
        self.todo_views = []           # every to-do list on screen (bubble and window)
        self.tick_id = None
        self.message = tk.StringVar(value='A little company for your working day.')
        self.next_text = tk.StringVar()
        self.paused_var = tk.BooleanVar(value=self.settings['paused'])
        self.visits_var = tk.BooleanVar(value=self.settings['surprise_visits'])
        self.kisses_var = tk.BooleanVar(value=self.settings['flying_kisses'])
        self.play_var = tk.BooleanVar(value=self.settings['pointer_play'])
        self.stay_var = tk.BooleanVar(value=self.settings['stay_on_screen'])
        self.closed = False
        choose_font(root)
        self.configure_style()
        root.title('MOODI · Your desk companion')
        root.protocol('WM_DELETE_WINDOW', self.quit)
        root.attributes('-topmost', self.settings['always_on_top'])
        from .companion import Companion
        self.companion = Companion(self)
        self.character = self.companion.character
        self.start_friends()
        self.create_controls()
        self.start_updates()
        self.refresh()
        self.tick_id = root.after(1000,self.tick)
        if start_prompt and not self.settings['paused']:
            root.after(700, self.companion.ask)
        else:
            root.after(700, self.companion.arrive)      # stays on screen even with nothing to ask

    def create_controls(self):
        self.controls=tk.Toplevel(self.root)
        self.controls.title('MOODI · Running between visits')
        self.controls.configure(bg=BG)
        self.controls.protocol('WM_DELETE_WINDOW',self.quit)
        body=tk.Frame(self.controls,bg=BG,padx=22,pady=20)
        body.pack(fill='both',expand=True)
        label(body,'MOODI is nearby',size=18,bold=True).pack(anchor='w')
        label(body,'I’ll walk in for a check-in, then head off-screen.\nKeep this window minimized to keep reminders running.',
              muted=True,wraplength=360,justify='left').pack(anchor='w',pady=(8,14))
        # Shown only when a newer MOODI is ready.
        self.update_anchor=tk.Frame(body,bg=BG,height=1)
        self.update_anchor.pack(fill='x')
        self.update_button=button(self.update_anchor,'Update MOODI',lambda:self.update_now(),primary=True)
        button(body,'Invite MOODI now',self.companion.ask,primary=True).pack(fill='x',pady=4)
        button(body,'Write an idea / progress',lambda:self.open_checkin(focus_idea=True)).pack(fill='x',pady=4)
        button(body,'To-do list',self.open_todos).pack(fill='x',pady=4)
        button(body,'Weekly report',self.open_weekly).pack(fill='x',pady=4)
        button(body,'Ask MOODI',self.open_ask).pack(fill='x',pady=4)
        button(body,'Friends',self.open_friends).pack(fill='x',pady=4)
        button(body,'My day & illustrated report',self.open_journal).pack(fill='x',pady=4)
        button(body,'Settings',self.open_settings).pack(fill='x',pady=4)
        tk.Checkbutton(body,text='Pause automatic visits',variable=self.paused_var,command=self.toggle_pause,
                       bg=BG,fg=INK,selectcolor=CARD,font=(FONT,10)).pack(anchor='w',pady=8)
        label(body,textvariable=self.next_text,muted=True,wraplength=360).pack(anchor='w')
        button(body,'Quit MOODI',self.quit).pack(fill='x',pady=(12,0))
        # Complete the window-manager handshake before starting a walking animation.
        # Some X11 managers briefly wait when a new normal window is iconified.
        self.controls.update_idletasks()
        self.controls.iconify()

    def configure_style(self):
        style = ttk.Style(self.root)
        if 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', padding=(10,7), font=(FONT,10))
        style.map('TNotebook.Tab', background=[('selected', CARD)], foreground=[('selected', INK)])
        style.configure('TCombobox', padding=7, font=(FONT,10))
        style.configure('Treeview', rowheight=30, font=(FONT,10), background=CARD, fieldbackground=CARD)
        style.configure('Treeview.Heading', font=(FONT,10,'bold'))

    def refresh(self):
        latest = self.store.latest()
        self.character.set_mood(latest['mood'] if latest else 'calm')
        self.update_next_text()
        if self.journal and self.journal.window.winfo_exists():
            self.journal.refresh()
        if self.weekly and self.weekly.window.winfo_exists():
            self.weekly.refresh()

    def update_next_text(self):
        if self.settings['paused']:
            self.next_text.set('Prompts paused. Manual check-ins are always here.')
        elif self.checkin:
            self.next_text.set('Your check-in is open. Take your time.')
        else:
            remaining = max(1, math.ceil(self.schedule.remaining()/60))
            self.next_text.set(f'Next check-in in {remaining} min · summary at {self.settings["summary_time"]}')

    def tick(self):
        if self.closed:
            return
        now = datetime.now().astimezone()
        if (not self.settings['paused'] and self.checkin is None and self.companion.bubble_mode != 'checkin'
                and self.companion.state not in ('entering','exiting')):
            if Schedule.summary_due(self.settings, now):
                try:
                    self.store.save_settings({'last_summary_day': now.date().isoformat()})
                    self.settings = self.store.settings()
                    self.companion.ask('summary')
                    self.message.set('Your day has a story. Here is what you recorded.')
                    self.schedule.reset()
                except (sqlite3.Error, OSError, ValueError) as error:
                    self.settings['paused'] = True
                    self.paused_var.set(True)
                    self.message.set(f'Prompts paused: {error}')
            elif self.schedule.due() and self.companion.bubble_mode != 'checkin':
                self.companion.ask()
            elif self.companion.visit_due():
                self.companion.visit()
        if not self.settings['paused']:
            self.check_deadlines(now)
        self.check_due_soon(now)                         # a deadline with a time: reminded even when paused
        self.check_reminders(now)                        # reminders the user asked for, also when paused
        self.companion.kiss_tick()                       # a flying kiss with hearts every two hours
        self.update_next_text()
        self.tick_id = self.root.after(1000,self.tick)

    def check_deadlines(self, now):
        """Deadlines, like a personal assistant: the first visit of the day lists what is due in
        the next three days (and anything overdue); on the due day MOODI reminds again after 15:00."""
        if self.companion.state in ('entering', 'exiting') or now.hour < 6:
            return
        today = now.date()
        try:
            if self.settings['last_deadline_day'] != today.isoformat():
                self.store.save_settings({'last_deadline_day': today.isoformat()})
                self.settings = self.store.settings()
                self.companion.remind_deadlines(self.store.deadlines(today, 3))
            elif now.hour >= 15 and self.settings['last_due_nudge_day'] != today.isoformat():
                self.store.save_settings({'last_due_nudge_day': today.isoformat()})
                self.settings = self.store.settings()
                # Tasks with a time have their own reminder an hour before.
                due_today = [t for t in self.store.deadlines(today, 0) if t['due'] == today.isoformat()]
                self.companion.remind_deadlines(due_today, afternoon=True)
        except (sqlite3.Error, OSError, ValueError):
            pass

    def check_due_soon(self, now):
        """An hour before a deadline with a time, MOODI walks up and asks how it is going."""
        if self.closed or self.companion.state in ('entering', 'exiting'):
            return
        try:
            for task in self.store.due_soon(now):
                self.store.mark_reminded(task['id'])
                self.companion.remind_soon(task, now)
        except (sqlite3.Error, OSError, ValueError):
            pass

    def set_reminder(self, text, now=None):
        """Set what a request like "I have a deadline at 10 pm. Remind me in 5 minutes and make sure
        I submitted at the deadline" asks for. Returns what MOODI says back."""
        from .assistant import parse_reminder, reminder_summary
        now = now or datetime.now().astimezone()
        plan = parse_reminder(text, now)
        if plan is None:
            return ''
        if plan['problem']:
            return plan['problem']
        try:
            todo_id = None
            if plan['task']:
                same = [t for t in self.store.todos() if not t['done'] and t['text'].lower() == plan['task'].lower()]
                if same:
                    todo_id = same[0]['id']
                    if plan['due'] is not None:
                        self.store.update_todo(todo_id, same[0]['text'], plan['due'])
                else:
                    todo_id = self.store.add_todo(plan['task'][:200], due=plan['due'])
                    plan['added'] = True
            if plan['remind_at']:
                self.store.add_reminder(plan['about'], plan['remind_at'], 'remind', todo_id)
                if todo_id is not None and isinstance(plan['due'], datetime) and \
                        plan['remind_at'] >= plan['due'] - timedelta(minutes=75):
                    self.store.mark_reminded(todo_id)       # your own reminder replaces the automatic hour-before one
            if plan['check_at']:
                about = plan['task'] or plan['about']
                if re.search(r'submit', plan['text'], flags=re.I) and 'submit' not in about.lower():
                    about = 'Submit: ' + about                  # so MOODI asks "Did you submit it?"
                self.store.add_reminder(about, plan['check_at'], 'check', todo_id)
        except (ValueError, sqlite3.Error, OSError) as error:
            return str(error)
        if todo_id is not None:
            self.todos_changed()
        return reminder_summary(plan, now.replace(tzinfo=None))

    def check_reminders(self, now):
        """Give the reminders whose time has come (a finished task needs no reminder)."""
        if self.closed or self.companion.state in ('entering', 'exiting'):
            return
        try:
            for reminder in self.store.due_reminders(now):
                self.store.finish_reminder(reminder['id'])
                task = self.store.todo(reminder['todo_id']) if reminder['todo_id'] is not None else None
                if reminder['todo_id'] is not None and (task is None or task['done']):
                    continue
                self.companion.remind_now(reminder, task, now)
        except (sqlite3.Error, OSError, ValueError):
            pass

    def edit_todo(self, todo_id):
        """Open the full to-do list with one task ready to edit (for "Move the deadline")."""
        self.open_todos()
        views = [view for view in self.todo_views if view.winfo_exists() and view.full]
        if views and todo_id is not None and any(t['id'] == todo_id for t in self.store.todos()):
            views[-1].start_edit(todo_id)

    def open_ask(self):
        if self.closed:
            return
        if self.ask_window and self.ask_window.window.winfo_exists():
            self.ask_window.window.deiconify()
            self.ask_window.window.lift()
            return
        from .ask_ui import AskWindow
        self.ask_window = AskWindow(self)

    def remember_question(self, question, result):
        self.questions = (self.questions + [(question, result)])[-20:]
        if self.ask_window and self.ask_window.window.winfo_exists():
            self.ask_window.show(question, result)

    def open_checkin(self, focus_idea=False):
        if self.closed:
            return
        if self.checkin and self.checkin.window.winfo_exists():
            self.checkin.window.deiconify()
            self.checkin.window.lift()
            if focus_idea:
                self.checkin.notebook.select(1)
                self.checkin.fields['idea'].focus_set()
            return
        try:
            self.companion.destroy_bubble()
            self.checkin = CheckIn(self, focus_idea)
            self.update_next_text()
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror('Could not open check-in', str(error), parent=self.root)

    def toggle_pause(self):
        try:
            self.store.save_settings({'paused':self.paused_var.get()})
            self.settings = self.store.settings()
            self.schedule.reset()
            if self.settings['paused']:
                self.companion.dismiss()
            self.update_next_text()
        except (sqlite3.Error, OSError, ValueError) as error:
            self.paused_var.set(self.settings['paused'])
            messagebox.showerror('Could not save settings', str(error), parent=self.root)

    def open_todos(self):
        if self.closed:
            return
        if self.todo_window and self.todo_window.winfo_exists():
            self.todo_window.deiconify()
            self.todo_window.lift()
            return
        win = self.todo_window = popup(self.root, 'MOODI · To-do', 460, 600)
        win.minsize(pixels(win, 340), pixels(win, 320))
        head = tk.Frame(win, bg=BG, padx=22, pady=16)
        head.pack(fill='x')
        label(head, 'What needs doing?', size=18, bold=True).pack(anchor='w')
        label(head, 'Tick a task when it is done. Open tasks stay on the list until you finish or remove them.',
              muted=True, wraplength=400, justify='left').pack(anchor='w', pady=(6, 0))
        scroll = ScrollFrame(win)
        scroll.pack(fill='both', expand=True)
        card = tk.Frame(scroll.content, bg=CARD, padx=16, pady=14)
        card.pack(fill='x', padx=22, pady=(0, 18))
        todo = TodoList(card, self, width=380, on_layout=scroll.bind_children)
        todo.pack(fill='x')
        todo.entry.focus_set()

    def open_weekly(self):
        if self.closed:
            return
        if self.weekly and self.weekly.window.winfo_exists():
            self.weekly.window.deiconify()
            self.weekly.window.lift()
            self.weekly.show(date.today())
            return
        try:
            self.weekly = WeeklyReport(self)
        except (sqlite3.Error, OSError, ValueError) as error:
            messagebox.showerror('Could not open the weekly report', str(error), parent=self.root)

    def todos_changed(self, ticked=False):
        """A task was added, ticked or removed: bring every list on screen up to date."""
        self.todo_views = [view for view in self.todo_views if view.winfo_exists()]
        for view in self.todo_views:
            view.refresh()
        if ticked:
            self.companion.cheer()
        if self.weekly and self.weekly.window.winfo_exists():
            self.weekly.refresh()
        if self.journal and self.journal.window.winfo_exists():
            self.journal.refresh()

    def toggle_stay(self):
        try:
            self.store.save_settings({'stay_on_screen':self.stay_var.get()})
            self.settings = self.store.settings()
            self.companion.set_stay(self.settings['stay_on_screen'])
        except (sqlite3.Error, OSError, ValueError) as error:
            self.stay_var.set(self.settings['stay_on_screen'])
            messagebox.showerror('Could not save settings', str(error), parent=self.root)

    def toggle_pointer_play(self):
        try:
            self.store.save_settings({'pointer_play':self.play_var.get()})
            self.settings = self.store.settings()
            if not self.settings['pointer_play'] and self.companion.chasing:
                self.companion.end_chase(False, quiet=True)
        except (sqlite3.Error, OSError, ValueError) as error:
            self.play_var.set(self.settings['pointer_play'])
            messagebox.showerror('Could not save settings', str(error), parent=self.root)

    def toggle_kisses(self):
        try:
            self.store.save_settings({'flying_kisses':self.kisses_var.get()})
            self.settings = self.store.settings()
        except (sqlite3.Error, OSError, ValueError) as error:
            self.kisses_var.set(self.settings['flying_kisses'])
            messagebox.showerror('Could not save settings', str(error), parent=self.root)

    def toggle_visits(self):
        try:
            self.store.save_settings({'surprise_visits':self.visits_var.get()})
            self.settings = self.store.settings()
            self.companion.plan_visit()
        except (sqlite3.Error, OSError, ValueError) as error:
            self.visits_var.set(self.settings['surprise_visits'])
            messagebox.showerror('Could not save settings', str(error), parent=self.root)

    def open_journal(self):
        if self.journal and self.journal.window.winfo_exists():
            self.journal.day.set(date.today().isoformat())
            self.journal.refresh()
            self.journal.window.deiconify()
            self.journal.window.lift()
        else:
            self.journal = Journal(self)

    def open_settings(self):
        if self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.lift()
            return
        win = self.settings_window = popup(self.root, 'MOODI · Your rhythm', 590, 570)
        body = tk.Frame(win,bg=BG,padx=26,pady=24)
        body.pack(fill='both',expand=True)
        label(body,'Make room for your day',size=21,bold=True).pack(anchor='w',pady=(0,18))
        label(body,'Ask me how I feel every (minutes)',bold=True).pack(anchor='w')
        interval = tk.StringVar(value=str(self.settings['interval_minutes']))
        ttk.Spinbox(body,from_=5,to=240,textvariable=interval).pack(fill='x',pady=(6,18))
        label(body,'Offer my daily summary at (24-hour time)',bold=True).pack(anchor='w')
        clock = tk.StringVar(value=self.settings['summary_time'])
        ttk.Entry(body,textvariable=clock).pack(fill='x',pady=(6,18))
        on_top = tk.BooleanVar(value=self.settings['always_on_top'])
        tk.Checkbutton(body,text='Keep the companion above other windows',variable=on_top,
                       bg=BG,fg=INK,selectcolor=CARD,font=(FONT,10)).pack(anchor='w')
        label(body,'Prompts run while MOODI is open. Right-click the character to pause or hide it.\nAfter sleep, only one prompt is offered. No missed prompts pile up.\nTimes follow your computer’s local clock.',muted=True,wraplength=510,justify='left').pack(anchor='w',pady=16)
        label(body,'Your journal stays on this device:',bold=True).pack(anchor='w')
        location = ttk.Entry(body)
        location.insert(0,str(self.store.path));location.configure(state='readonly')
        location.pack(fill='x',pady=(5,12))
        def save():
            try:
                value = int(interval.get())
                self.store.save_settings({'interval_minutes':value,'summary_time':clock.get().strip(),
                                          'always_on_top':on_top.get()})
                self.settings = self.store.settings()
                self.root.attributes('-topmost',self.settings['always_on_top'])
                self.schedule.interval_minutes = value
                self.schedule.reset()
                self.update_next_text()
                win.destroy()
            except (ValueError,sqlite3.Error,OSError) as error:
                messagebox.showerror('Check your settings',str(error),parent=win)
        button(body,'Save my rhythm',save,primary=True).pack(fill='x',pady=(8,0))

    # ---- friends ----
    def start_friends(self):
        """Friends run on a small background thread; they stay quiet until turned on."""
        from .friends import FriendsService
        try:
            self.friends = FriendsService(self.root, self.store.folder,
                                          on_message=self.friend_message,
                                          on_requests=self.companion.friend_requests,
                                          on_change=self.friends_changed)
        except (OSError, RuntimeError):
            self.friends = None

    def friend_message(self, message_name, kind, uid=None):
        self.companion.friend_message(message_name, kind, uid)

    def friends_changed(self):
        if self.friends_window and self.friends_window.window.winfo_exists():
            self.friends_window.refresh()

    def open_friends(self):
        if self.closed:
            return
        if not self.friends:
            messagebox.showerror('Friends are not available', 'MOODI could not start its friends service.', parent=self.root)
            return
        if self.friends_window and self.friends_window.window.winfo_exists():
            self.friends_window.window.deiconify()
            self.friends_window.window.lift()
            self.friends_window.refresh()
            return
        from .friends_ui import FriendsWindow
        self.friends_window = FriendsWindow(self)

    def send_to_friend(self, uid, friend_name, kind, report=None):
        """Send a hi or hearts. `report(text)` shows how it went (default: MOODI says it)."""
        what = 'hi' if kind == 'hi' else 'hearts'
        say = report or (lambda text: self.companion.note(text, face='worried'))
        if not self.friends or not self.friends.enabled:
            say('Friends are off. Open Friends from my right-click menu to turn them on.')
            return
        def done(_):
            self.companion.sent_to_friend(kind)
            if report:
                report(f'Sent {what} to {friend_name}.')
        self.friends.run(lambda: self.friends.client.send(uid, kind), done, say)

    def send_to_friend_named(self, kind, friend_name, report):
        """"send hi to Maya": find Maya among the friends, then send."""
        what = 'hi' if kind == 'hi' else 'hearts'
        if not self.friends or not self.friends.enabled:
            report('Friends are off. Open Friends from my right-click menu to turn them on.')
            return
        def task():
            friend = self.friends.client.find_friend(friend_name)
            self.friends.client.send(friend['uid'], kind)
            return friend['name']
        def done(found):
            self.companion.sent_to_friend(kind)
            report(f'Sent {what} to {found}.')
        self.friends.run(task, done, report)

    def accept_friend(self, uid, friend_name, report=None):
        say = report or (lambda text: self.companion.note(text, face='worried'))
        def done(_):
            self.friends.requests = [r for r in self.friends.requests if r['uid'] != uid]
            self.companion.mail = [m for m in self.companion.mail if not (m['kind'] == 'request' and m['uid'] == uid)]
            if report:
                report(f'You and {friend_name} are friends now.')
            self.companion.sent_to_friend('hearts')
            self.friends_changed()
        self.friends.run(lambda: self.friends.client.accept(uid, friend_name), done, say)

    # ---- updates ----
    def background(self, task, done, failed):
        """Run `task` on a thread; `done(result)` or `failed(message)` then runs in Tk."""
        import threading, queue
        results = queue.Queue(maxsize=1)
        def work():
            try:
                results.put((done, task()))
            except Exception as error:                     # shown to the person as a message
                results.put((failed, str(error)))
        threading.Thread(target=work, name='moodi-background', daemon=True).start()
        def wait():
            if self.closed:
                return
            try:
                callback, value = results.get_nowait()
            except queue.Empty:
                self.root.after(300, wait)
                return
            callback(value)
        self.root.after(300, wait)

    def start_updates(self):
        from . import updater, __version__
        state = updater.load_state(self.store.folder)
        if state.get('just_updated'):
            note = state.pop('just_updated_notes', '') or ''
            state.pop('just_updated')
            self.companion.note(f'I am updated to version {__version__}.',
                                (note + ' ' if note else '') + 'Your journal is just as you left it.', face='proud')
            try:
                updater.save_state(self.store.folder, state)
            except OSError:
                pass
        if os.environ.get('MOODI_NO_UPDATE_CHECK'):
            return
        self.update_timer = self.root.after(60 * 1000, self.check_updates)

    def check_updates(self, manual=False):
        """Ask GitHub whether a newer MOODI exists (every few hours, or from the menu)."""
        from . import updater
        if self.closed:
            return
        if not manual:
            self.update_timer = self.root.after(updater.CHECK_HOURS * 3600 * 1000, self.check_updates)
        def done(info):
            self.update_info = info
            self.show_update_controls()
            if info:
                state = updater.load_state(self.store.folder)
                waited = time.time() - float(state.get('later_at', 0) or 0)
                if manual or state.get('later_version') != info['version'] or waited > 24 * 3600:
                    self.companion.offer_update(info)
            elif manual:
                from . import __version__
                self.companion.note(f'MOODI is up to date (version {__version__}).')
        def failed(message):
            if manual:
                self.companion.note('I could not check for updates.', message, face='worried')
        self.background(updater.check, done, failed)

    def update_menu_index(self):
        menu = self.companion.menu
        for i in range(menu.index('end') + 1):
            if menu.type(i) == 'command':
                text = menu.entrycget(i, 'label')
                if text == 'Check for updates' or text.startswith('Update MOODI'):
                    return i
        return None

    def show_update_controls(self):
        info = self.update_info
        index = self.update_menu_index()
        if index is not None:
            if info:
                self.companion.menu.entryconfigure(index, label=f'Update MOODI to {info["version"]}', command=self.update_now)
            else:
                self.companion.menu.entryconfigure(index, label='Check for updates',
                                                   command=lambda: self.check_updates(manual=True))
        if info:
            self.update_button.configure(text=f'Update MOODI to {info["version"]}')
            self.update_button.pack(fill='x', pady=4)
        else:
            self.update_button.pack_forget()

    def update_later(self, version):
        from . import updater
        try:
            state = updater.load_state(self.store.folder)
            state.update(later_version=version, later_at=time.time())
            updater.save_state(self.store.folder, state)
        except OSError:
            pass

    def update_now(self):
        """The Update button: back up the journal, fetch the new MOODI, install it, restart."""
        from . import updater, __version__
        info = self.update_info
        if self.updating or self.closed:
            return
        if not info:
            self.check_updates(manual=True)
            return
        if self.checkin and self.checkin.dirty():
            if not messagebox.askyesno('Update MOODI?', 'Your open check-in has unsaved changes. '
                                       'Updating restarts MOODI and they will be lost. Update anyway?', parent=self.root):
                return
        try:                                                # the journal first, on this thread
            backup = updater.backup_journal(self.store.db, self.store.folder, __version__)
        except (sqlite3.Error, OSError) as error:
            self.companion.note('The update did not start.', f'MOODI could not back up your journal first ({error}). '
                                'Nothing was changed.', face='worried')
            return
        self.updating = True
        self.companion.note(f'Updating to version {info["version"]}…',
                            'This takes a few seconds. Your journal is backed up.', face='excited')
        def done(result):
            state = updater.load_state(self.store.folder)
            for key in ('later_version', 'later_at'):
                state.pop(key, None)
            state.update(just_updated=result['version'], just_updated_notes=info.get('notes', ''))
            try:
                updater.save_state(self.store.folder, state)
            except OSError:
                pass
            print(f'MOODI {result["version"]} installed ({result["files"]} files). Journal backup: {backup}', flush=True)
            if not result['packages_ok']:
                print('MOODI updated, but installing Python packages from requirements.txt did not finish.', flush=True)
            try:
                updater.restart()
            except OSError as error:
                self.updating = False
                self.companion.note('The update is installed. Please start MOODI again.', str(error))
                return
            self.root.after(800, lambda: self.quit(force=True))
        def failed(message):
            self.updating = False
            self.companion.note('The update did not work.', f'{message} MOODI is still version {__version__} '
                                'and your journal is safe.', face='worried')
        self.background(lambda: updater.update(None, self.store.folder, info['version']), done, failed)

    def quit(self, force=False):
        if not force and self.checkin and self.checkin.dirty():
            if not messagebox.askyesno('Quit MOODI?', 'Your open check-in has unsaved changes. Discard them and quit?', parent=self.root):
                return
        if self.closed:
            return
        self.closed = True

        if self.friends:
            self.friends.close()
        if self.tick_id:
            self.root.after_cancel(self.tick_id)
        self.store.close()
        self.root.destroy()


class Journal:
    def __init__(self, app):
        self.app = app
        self.window = popup(app.root,'MOODI · My day',940,760)
        self.day = tk.StringVar(value=date.today().isoformat())
        self.status = tk.StringVar()
        header = tk.Frame(self.window,bg=BG,padx=24,pady=18)
        header.pack(fill='x')
        label(header,'Your day, with a little perspective.',size=20,bold=True).pack(anchor='w',pady=(0,12))
        controls = tk.Frame(header,bg=BG)
        controls.pack(fill='x')
        label(controls,'Date').pack(side='left',padx=(0,8))
        self.date_box = ttk.Combobox(controls,textvariable=self.day,width=13)
        self.date_box.pack(side='left')
        self.date_box.bind('<<ComboboxSelected>>',lambda _:self.refresh())
        self.date_box.bind('<Return>',lambda _:self.refresh())
        button(controls,'Show day',self.refresh).pack(side='left',padx=8)
        button(controls,'Export summary .md',self.export_summary,primary=True).pack(side='right')
        report_controls=tk.Frame(header,bg=BG)
        report_controls.pack(fill='x',pady=(12,0))
        button(report_controls,'Make illustrated day card',self.open_share,primary=True).pack(side='left')
        button(report_controls,'AI reflection (optional)',self.open_ai).pack(side='left',padx=10)
        button(report_controls,'My day as a comic',self.open_comic).pack(side='left')
        self.ai_window=None
        bottom=tk.Frame(self.window,bg=BG,padx=24,pady=12)
        bottom.pack(side='bottom',fill='x')
        button(bottom,'Export all data .json',self.export_data).pack(side='left')
        label(bottom,textvariable=self.status,muted=True,wraplength=480).pack(side='right')
        notebook=ttk.Notebook(self.window)
        notebook.pack(fill='both',expand=True,padx=24,pady=(0,8))
        summary_frame=tk.Frame(notebook,bg=CARD)
        history_frame=tk.Frame(notebook,bg=CARD)
        visual_frame=tk.Frame(notebook,bg=BG)
        notebook.add(summary_frame,text=' Daily reflection ')
        notebook.add(visual_frame,text=' Day in pictures ')
        notebook.add(history_frame,text=' Check-ins & details ')
        visual_scroll=ScrollFrame(visual_frame)
        visual_scroll.pack(fill='both',expand=True)
        self.visual_preview=tk.Label(visual_scroll.content,bg=BG,fg=MUTED,font=(FONT,11))
        self.visual_preview.pack(pady=14)
        self.visual_stamp=None
        self.summary=tk.Text(summary_frame,wrap='word',bg=CARD,fg=INK,font=(FONT,11),relief='flat',
                             padx=24,pady=20,spacing1=3,spacing3=4)
        summary_bar=ttk.Scrollbar(summary_frame,orient='vertical',command=self.summary.yview)
        self.summary.configure(yscrollcommand=summary_bar.set)
        summary_bar.pack(side='right',fill='y');self.summary.pack(fill='both',expand=True)
        self.summary.tag_configure('title',font=(FONT,18,'bold'),foreground=PURPLE,spacing3=14)
        self.summary.tag_configure('heading',font=(FONT,13,'bold'),foreground=PURPLE,spacing1=12,spacing3=8)
        self.summary.tag_configure('subheading',font=(FONT,11,'bold'),spacing1=8)
        self.tree=ttk.Treeview(history_frame,columns=('time','mood','topic','pressure'),show='headings',height=6,selectmode='browse')
        for key,title,width in [('time','Time',70),('mood','Feeling',130),('topic','Project / issue',300),('pressure','Pressure',85)]:
            self.tree.heading(key,text=title)
            self.tree.column(key,width=width,minwidth=55,stretch=key=='topic')
        tree_bar=ttk.Scrollbar(history_frame,orient='vertical',command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_bar.set)
        tree_bar.pack(side='right',fill='y')
        self.tree.pack(fill='x',padx=14,pady=14)
        self.tree.bind('<<TreeviewSelect>>',self.show_detail)
        self.detail=tk.Text(history_frame,wrap='word',height=10,font=(FONT,11),relief='flat',padx=15,pady=10,bg=CARD,fg=INK)
        detail_bar=ttk.Scrollbar(history_frame,orient='vertical',command=self.detail.yview)
        self.detail.configure(yscrollcommand=detail_bar.set)
        detail_bar.pack(side='right',fill='y')
        self.detail.pack(fill='both',expand=True)
        self.detail.configure(state='disabled')
        button(history_frame,'Delete selected check-in',self.delete_selected).pack(anchor='e',padx=14,pady=10)
        self.rows=[]
        self.refresh()

    def refresh(self):
        try:
            date.fromisoformat(self.day.get())
            self.rows=self.app.store.entries(self.day.get())
            days=sorted(set(self.app.store.days()+[date.today().isoformat()]),reverse=True)
            self.date_box.configure(values=days)
            self.markdown=daily_summary(self.day.get(),self.rows,self.app.store.todos_done(self.day.get()))
            report=self.app.store.reflection(self.day.get(),fingerprint(self.rows))
            if report:
                self.markdown+=reflection_markdown(report)
            self.summary.configure(state='normal')
            self.summary.delete('1.0','end')
            for line in self.markdown.splitlines():
                tag='title' if line.startswith('# ') else 'heading' if line.startswith('## ') else 'subheading' if line.startswith('### ') else ''
                display=line.lstrip('#').strip() if tag else line
                self.summary.insert('end',display+'\n',tag)
            self.summary.configure(state='disabled')
            self.refresh_visual()
            self.tree.delete(*self.tree.get_children())
            for e in self.rows:
                clock=datetime.fromisoformat(e['timestamp']).strftime('%H:%M')
                self.tree.insert('', 'end',iid=str(e['id']),values=(clock,MOODS[e['mood']][0],e['topic'] or 'General',f'{e["pressure"]}/5'))
            self.detail.configure(state='normal');self.detail.delete('1.0','end');self.detail.insert('end','Select a check-in above to read its full notes, ideas, and progress.');self.detail.configure(state='disabled')
            self.status.set(f'{len(self.rows)} check-ins · local time · saved on your device')
        except (ValueError,sqlite3.Error,OSError) as error:
            messagebox.showerror('Could not load day',str(error),parent=self.window)

    def refresh_visual(self):
        stamp=(self.day.get(),fingerprint(self.rows))
        if self.visual_stamp==stamp:
            return
        try:
            from PIL import Image, ImageTk
            from .cards import card_data, render_card
            image=render_card(card_data(self.day.get(),self.rows))
            width=min(pixels(self.window,540),1080)
            image=image.resize((width,round(image.height*width/image.width)),Image.Resampling.LANCZOS)
            self.visual_photo=ImageTk.PhotoImage(image,master=self.window)
            self.visual_preview.configure(image=self.visual_photo,text='')
        except ImportError:
            self.visual_preview.configure(text='Enable illustrated reports with the setup launcher.\nSee README.md for instructions.',image='')
        self.visual_stamp=stamp

    def show_detail(self,_=None):
        chosen=self.tree.selection()
        if not chosen:
            return
        entry=next((e for e in self.rows if str(e['id'])==chosen[0]),None)
        if entry is None:
            return
        text=(f"{MOODS[entry['mood']][0]} · {entry['topic'] or 'General'}\n"
              f"{entry['timestamp']}\nIntensity {entry['intensity']}/5 · pressure {entry['pressure']}/5\n\n"
              f"FEELING / CONTEXT\n{entry['note'] or '—'}\n\nIDEAS\n{entry['idea'] or '—'}\n\nWORK PROGRESS\n{entry['progress'] or '—'}")
        self.detail.configure(state='normal');self.detail.delete('1.0','end');self.detail.insert('end',text);self.detail.configure(state='disabled')

    def delete_selected(self):
        selected=self.tree.selection()
        if not selected:
            self.status.set('Select a check-in to delete.')
            return
        if not messagebox.askyesno('Delete this check-in?','This permanently removes its feeling, notes, ideas, and progress. Export a backup first if needed.',parent=self.window):
            return
        try:
            self.app.store.delete(int(selected[0]))
            self.app.refresh()
        except (sqlite3.Error,OSError) as error:
            messagebox.showerror('Could not delete',str(error),parent=self.window)

    def export_summary(self):
        try:
            rows=self.app.store.entries(self.day.get())
            content=daily_summary(self.day.get(),rows,self.app.store.todos_done(self.day.get()))
            report=self.app.store.reflection(self.day.get(),fingerprint(rows))
            if report:
                content+=reflection_markdown(report)
        except (ValueError,sqlite3.Error) as error:
            messagebox.showerror('Choose a valid day',str(error),parent=self.window)
            return
        path=filedialog.asksaveasfilename(parent=self.window,title='Save daily summary',defaultextension='.md',
             initialfile=f'moodi-{self.day.get()}.md',filetypes=[('Markdown','*.md')])
        if path:
            self.write_export(path,content)

    def open_share(self):
        try:
            date.fromisoformat(self.day.get())
            from .report_ui import ShareWindow
            ShareWindow(self)
        except ImportError:
            messagebox.showinfo('Enable visual cards',
                'Visual cards need Pillow. In the MOODI project folder, run:\n\npython -m pip install -r requirements.txt\n\nThen restart MOODI. Your journal still works without it.',parent=self.window)
        except (ValueError,sqlite3.Error,OSError) as error:
            messagebox.showerror('Could not make card',str(error),parent=self.window)

    def open_comic(self):
        try:
            date.fromisoformat(self.day.get())
            from .report_ui import ComicWindow
            ComicWindow(self)
        except ImportError:
            messagebox.showinfo('Enable pictures',
                'Pictures need Pillow. In the MOODI project folder, run:\n\npython -m pip install -r requirements.txt\n\nThen restart MOODI.',parent=self.window)
        except (ValueError,sqlite3.Error,OSError) as error:
            messagebox.showerror('Could not draw the picture',str(error),parent=self.window)

    def open_ai(self):
        try:
            date.fromisoformat(self.day.get())
            if self.ai_window and self.ai_window.window.winfo_exists():
                self.ai_window.window.deiconify()
                self.ai_window.window.lift()
                return
            from .report_ui import AIWindow
            self.ai_window=AIWindow(self)
        except (ValueError,sqlite3.Error,OSError) as error:
            messagebox.showerror('Could not open reflection',str(error),parent=self.window)

    def export_data(self):
        path=filedialog.asksaveasfilename(parent=self.window,title='Back up your journal',defaultextension='.json',
             initialfile=f'moodi-backup-{date.today().isoformat()}.json',filetypes=[('JSON','*.json')])
        if path:
            try:
                content=json.dumps(self.app.store.backup(),ensure_ascii=False,indent=2)
                self.write_export(path,content)
            except (sqlite3.Error,OSError) as error:
                messagebox.showerror('Could not export',str(error),parent=self.window)

    def write_export(self,path,content):
        try:
            Path(path).write_text(content,encoding='utf-8')
            self.status.set(f'Saved {Path(path).name}')
        except OSError as error:
            messagebox.showerror('Could not export',str(error),parent=self.window)
