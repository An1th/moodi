"""Opt-in AI and local social-card windows."""
from datetime import date
from pathlib import Path
import json
import os
import queue
import sqlite3
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from .app import BG, CARD, INK, MUTED, FONT, button, label, popup, pixels, ScrollFrame
from .cards import card_data, default_caption, render_card
from .comic import render_comic
from .insights import (DEFAULT_LOCAL_MODEL, PROMPT_NOTE, build_payload, fingerprint, generate_local, image_prompt, local_models,
                       reflection_markdown, scene_prompt_local, template_scene)


class AIWindow:
    """Reflection with a free local model (Ollama). Journal data stays on this computer."""
    def __init__(self,journal):
        self.journal=journal
        self.app=journal.app
        self.day=journal.day.get()
        self.entries=self.app.store.entries(self.day)
        self.stamp=fingerprint(self.entries)
        self.window=popup(journal.window,f'MOODI · AI reflection · {self.day}',790,820)
        self.busy=False
        self.inbox=queue.Queue()
        self.includes=tk.BooleanVar(value=True)
        self.model=tk.StringVar(value=DEFAULT_LOCAL_MODEL)
        self.status=tk.StringVar(value='Checking for Ollama on this computer…')
        footer=tk.Frame(self.window,bg=BG,padx=22,pady=14)
        footer.pack(side='bottom',fill='x')
        label(footer,textvariable=self.status,muted=True,wraplength=700,anchor='w',justify='left').pack(fill='x',pady=(0,8))
        self.send=button(footer,'Reflect on my day (on this computer)',self.start,primary=True)
        self.send.pack(fill='x')
        scroll=ScrollFrame(self.window);scroll.pack(fill='both',expand=True)
        body=tk.Frame(scroll.content,bg=BG,padx=24,pady=20);body.pack(fill='both',expand=True)
        label(body,'A thoughtful look back',size=22,bold=True).pack(anchor='w')
        label(body,f'{self.day} · {len(self.entries)} check-ins',muted=True).pack(anchor='w',pady=(6,12))
        label(body,'A free AI model running on your own computer (through Ollama) reads your check-ins and writes a reflection. '
                   'No API key, no account, and nothing is sent over the internet. Nothing runs automatically at 8 PM.',
              muted=True,wraplength=710,justify='left').pack(anchor='w',pady=(0,12))
        row=tk.Frame(body,bg=BG);row.pack(fill='x',pady=(0,12))
        label(row,'Local model').pack(side='left',padx=(0,10))
        self.model_box=ttk.Combobox(row,textvariable=self.model)
        self.model_box.pack(side='left',fill='x',expand=True)
        button(row,'Check again',self.check_ollama).pack(side='left',padx=(8,0))
        self.notes_checkbox=tk.Checkbutton(body,text='Include my project names, notes, ideas, and work progress (they stay on this computer)',variable=self.includes,
                      command=self.update_preview,bg=BG,fg=INK,selectcolor=CARD,font=(FONT,10),wraplength=pixels(body,690),justify='left')
        self.notes_checkbox.pack(anchor='w',pady=(0,12))
        label(body,'What the model will read',bold=True).pack(anchor='w',pady=(0,6))
        self.preview=self.textbox(body,10)
        heading=tk.Frame(body,bg=BG);heading.pack(fill='x',pady=(16,6))
        label(heading,'AI reflection',bold=True).pack(side='left')
        button(heading,'See it as a comic',lambda:ComicWindow(self.journal)).pack(side='right')
        self.output=self.textbox(body,12)
        report=self.app.store.reflection(self.day,self.stamp)
        self.set_text(self.output,reflection_markdown(report) if report else 'No reflection yet. Press the button below when you are ready.')
        # Prompt of the day: a detailed description of the day as a picture, to copy into ChatGPT.
        label(body,'Prompt of the day',bold=True).pack(anchor='w',pady=(18,4))
        label(body,PROMPT_NOTE+' MOODI writes it on this computer together with the reflection and sends nothing anywhere.',
              muted=True,wraplength=710,justify='left').pack(anchor='w',pady=(0,8))
        look=tk.Frame(body,bg=BG);look.pack(fill='x',pady=(0,8))
        label(look,'How you look in the picture (optional, remembered)').pack(side='left',padx=(0,10))
        self.appearance=tk.StringVar(value=self.app.store.settings().get('appearance',''))
        ttk.Entry(look,textvariable=self.appearance).pack(side='left',fill='x',expand=True)
        self.prompt_box=self.textbox(body,8)
        tools=tk.Frame(body,bg=BG);tools.pack(fill='x',pady=(8,0))
        self.copy_button=button(tools,'Copy the prompt',self.copy_prompt,primary=True)
        self.copy_button.pack(side='left')
        self.rewrite_button=button(tools,'Write the prompt again',self.rewrite_prompt)
        self.rewrite_button.pack(side='left',padx=8)
        self.show_prompt(report)
        self.update_preview();scroll.bind_children()
        self.check_ollama()

    def textbox(self,parent,height):
        frame=tk.Frame(parent,bg=CARD);frame.pack(fill='both',expand=True)
        text=tk.Text(frame,height=height,wrap='word',font=(FONT,10),bg=CARD,fg=INK,relief='flat',padx=12,pady=12)
        bar=ttk.Scrollbar(frame,orient='vertical',command=text.yview)
        text.configure(yscrollcommand=bar.set,state='disabled')
        bar.pack(side='right',fill='y');text.pack(fill='both',expand=True)
        return text

    @staticmethod
    def set_text(widget,text):
        widget.configure(state='normal');widget.delete('1.0','end');widget.insert('end',text);widget.configure(state='disabled')

    def show_prompt(self,report):
        prompt=((report or {}).get('result') or {}).get('image_prompt','')
        self.prompt=prompt.strip() if isinstance(prompt,str) else ''
        self.set_text(self.prompt_box,self.prompt or ('No prompt yet. It is written together with the reflection.' if not report else
                                                      'This reflection has no prompt yet. Press "Write the prompt again".'))

    def copy_prompt(self):
        if not self.prompt:
            self.status.set('There is no prompt to copy yet. Reflect on your day first.');return
        self.window.clipboard_clear();self.window.clipboard_append(self.prompt);self.window.update()
        self.status.set('Prompt copied. Paste it into ChatGPT to get your picture.')

    def look(self):
        """The optional description of the user, remembered for next time."""
        text=self.appearance.get().strip()[:200]
        try:self.app.store.save_settings({'appearance':text})
        except (sqlite3.Error,OSError,ValueError):pass
        return text

    @staticmethod
    def write_prompt(payload,look,model):
        """The scene of the day from the local model; a simple one if the model is not available."""
        try:scene=scene_prompt_local(payload,look,model)
        except ValueError:scene=template_scene(payload,look)
        return image_prompt(scene)

    def rewrite_prompt(self):
        if self.busy:return
        if not self.app.store.reflection(self.day,self.stamp):
            self.status.set('Reflect on your day first. The prompt is written together with the reflection.');return
        payload=self.payload;model=self.model.get().strip() or DEFAULT_LOCAL_MODEL;look=self.look()
        self.busy=True;self.send.configure(state='disabled');self.rewrite_button.configure(state='disabled')
        self.status.set('Writing the prompt on this computer…')
        def work():
            try:self.inbox.put(('prompt',self.write_prompt(payload,look,model),None))
            except Exception:self.inbox.put(('prompt',None,'Could not write the prompt. Your journal is unchanged.'))
        threading.Thread(target=work,daemon=True).start()
        self.window.after(150,self.poll)

    def update_preview(self):
        self.payload=build_payload(self.day,self.entries,self.includes.get())
        self.set_text(self.preview,json.dumps(self.payload,ensure_ascii=False,indent=2))

    def check_ollama(self):
        """Look up installed models in the background so the window never freezes."""
        def work():
            try:self.inbox.put(('models',local_models(),None))
            except ValueError as error:self.inbox.put(('models',None,str(error)))
        threading.Thread(target=work,daemon=True).start()
        self.window.after(150,self.poll)

    def show_models(self,models,error):
        if error:
            self.status.set('Ollama is not running on this computer. To set it up once, run in a terminal:   '
                            'curl -fsSL https://ollama.com/install.sh | sh   then   ollama pull '+DEFAULT_LOCAL_MODEL+'   and press Check again.')
            return
        self.model_box.configure(values=models)
        if not models:
            self.status.set(f'Ollama is running but has no models yet. In a terminal run:  ollama pull {DEFAULT_LOCAL_MODEL}')
            return
        names={m.split(':')[0] for m in models}|set(models)
        if self.model.get() not in names:
            self.model.set(models[0])
        self.status.set(f'Ready. Ollama found {len(models)} model(s). The first reflection can take a minute while the model loads.')

    def start(self):
        if self.busy:
            return
        if not self.entries:
            self.status.set('Save at least one check-in first.');return
        if fingerprint(self.app.store.entries(self.day))!=self.stamp:
            self.status.set('Your journal changed. Close this window and reopen AI reflection for the latest entries.');return
        payload=self.payload;model=self.model.get().strip();include_notes=self.includes.get();look=self.look()
        self.busy=True
        self.send.configure(state='disabled');self.rewrite_button.configure(state='disabled')
        self.notes_checkbox.configure(state='disabled')
        self.status.set('Reflecting on this computer… This can take a little while. You can keep using MOODI.')
        # Tk widgets and SQLite stay on the UI thread. The worker only talks to Ollama.
        def work():
            try:
                result=generate_local(payload,model)
                result=dict(result,image_prompt=self.write_prompt(payload,look,model))
                self.inbox.put(('reflection',(result,model,include_notes),None))
            except ValueError as error:self.inbox.put(('reflection',None,str(error)))
            except Exception:self.inbox.put(('reflection',None,'Could not complete the reflection. Your journal is unchanged.'))
        threading.Thread(target=work,daemon=True).start()
        self.window.after(150,self.poll)

    def poll(self):
        if not self.window.winfo_exists():
            return
        try:kind,value,error=self.inbox.get_nowait()
        except queue.Empty:
            self.window.after(150,self.poll);return
        if kind=='models':
            self.show_models(value,error)
            if self.busy:self.window.after(150,self.poll)
            return
        self.busy=False
        self.send.configure(state='normal');self.notes_checkbox.configure(state='normal');self.rewrite_button.configure(state='normal')
        if error:
            self.status.set(error);return
        if kind=='prompt':
            try:
                report=self.app.store.reflection(self.day,self.stamp)
                if not report:
                    self.status.set('The journal changed. Reopen this window and reflect again.');return
                self.app.store.save_reflection(self.day,self.stamp,dict(report['result'],image_prompt=value),report['model'],report['includes_notes'])
                report=self.app.store.reflection(self.day,self.stamp)
                self.set_text(self.output,reflection_markdown(report));self.show_prompt(report)
                if self.journal.window.winfo_exists():self.journal.refresh()
                self.status.set('A new prompt of the day is ready. Copy it into ChatGPT to get your picture.')
            except (sqlite3.Error,OSError,ValueError) as problem:
                self.status.set(f'Could not save the prompt: {problem}')
            return
        result,model,includes=value
        try:
            if fingerprint(self.app.store.entries(self.day))!=self.stamp:
                self.status.set('The journal changed while the model was working. Reopen this window to reflect on the latest entries.');return
            self.app.store.save_reflection(self.day,self.stamp,result,f'{model} (local)',includes)
            report=self.app.store.reflection(self.day,self.stamp)
            self.set_text(self.output,reflection_markdown(report));self.show_prompt(report)
            if self.journal.window.winfo_exists():self.journal.refresh()
            self.status.set('Reflection and prompt of the day saved and added to the daily report. Read it with a pinch of salt: it is a small model, not a diagnosis.')
        except (sqlite3.Error,OSError,ValueError) as error:
            self.status.set(f'Could not save reflection: {error}')


class ShareWindow:
    def __init__(self,journal):
        from PIL import ImageTk
        self.ImageTk=ImageTk
        self.journal=journal
        self.app=journal.app
        self.day=journal.day.get()
        entries=self.app.store.entries(self.day)
        self.data=card_data(self.day,entries)
        self.report=self.app.store.reflection(self.day,fingerprint(entries))
        self.window=popup(journal.window,'MOODI · Make a day card',760,850)
        self.caption=tk.StringVar(value=default_caption(self.data))
        self.pressure=tk.BooleanVar(value=True)
        self.format=tk.StringVar(value='Portrait · 1080 × 1350')
        self.status=tk.StringVar(value='Preview only. Nothing is posted or uploaded.')
        footer=tk.Frame(self.window,bg=BG,padx=22,pady=12)
        footer.pack(side='bottom',fill='x')
        label(footer,textvariable=self.status,muted=True,wraplength=700).pack(pady=(0,8))
        button(footer,'Save PNG for sharing',self.export,primary=True).pack(fill='x')
        scroll=ScrollFrame(self.window);scroll.pack(fill='both',expand=True)
        body=tk.Frame(scroll.content,bg=BG,padx=22,pady=18);body.pack(fill='both',expand=True)
        label(body,'Your day, illustrated.',size=22,bold=True).pack(anchor='w')
        label(body,'The card includes mood counts, idea/progress counts, and optional pressure ratings. It never automatically includes your notes, project names, or AI reflection.',
              muted=True,wraplength=680,justify='left').pack(anchor='w',pady=(8,12))
        label(body,'Caption — edit before sharing',bold=True).pack(anchor='w')
        ttk.Entry(body,textvariable=self.caption).pack(fill='x',pady=(6,10))
        self.caption.trace_add('write',lambda *_:self.redraw())
        controls=tk.Frame(body,bg=BG);controls.pack(fill='x',pady=(0,12))
        tk.Checkbutton(controls,text='Include pressure chart',variable=self.pressure,command=self.redraw,
                       bg=BG,fg=INK,selectcolor=CARD,font=(FONT,10)).pack(side='left')
        combo=ttk.Combobox(controls,textvariable=self.format,state='readonly',width=25,
                           values=['Portrait · 1080 × 1350','Story · 1080 × 1920'])
        combo.pack(side='right');combo.bind('<<ComboboxSelected>>',lambda _:self.redraw())
        if self.report:
            button(body,'Use AI caption (review before sharing)',self.use_ai_caption).pack(anchor='w',pady=(0,12))
        self.preview=tk.Label(body,bg=BG)
        self.preview.pack(pady=8)
        self.redraw();scroll.bind_children()

    def use_ai_caption(self):
        self.caption.set(self.report['result']['caption'])

    def redraw(self):
        if not hasattr(self,'preview'):
            return
        from PIL import Image
        self.image=render_card(self.data,self.caption.get(),self.pressure.get(),self.format.get().startswith('Story'))
        width=min(pixels(self.window,500),1000)
        preview=self.image.resize((width,round(self.image.height*width/self.image.width)),Image.Resampling.LANCZOS)
        self.photo=self.ImageTk.PhotoImage(preview,master=self.window)
        self.preview.configure(image=self.photo)

    def export(self):
        path=filedialog.asksaveasfilename(parent=self.window,title='Save your illustrated day',defaultextension='.png',
              initialfile=f'moodi-day-{self.day}.png',filetypes=[('PNG image','*.png')])
        if path:
            try:
                self.image.save(path,format='PNG')
                self.status.set(f'Saved {Path(path).name}. Review the image before posting it yourself.')
            except OSError as error:
                messagebox.showerror('Could not save card',str(error),parent=self.window)


class ComicWindow:
    """The day's check-ins (and the AI reflection, if any) drawn as a comic."""
    def __init__(self,journal):
        from PIL import ImageTk
        self.ImageTk=ImageTk
        self.journal=journal
        self.app=journal.app
        self.day=journal.day.get()
        self.entries=self.app.store.entries(self.day)
        self.report=self.app.store.reflection(self.day,fingerprint(self.entries))
        self.window=popup(journal.window,f'MOODI · My day in pictures · {self.day}',760,880)
        self.format=tk.StringVar(value='Portrait · 1080 × 1350')
        hint=('Captions come from your AI reflection.' if self.report and self.report['result'].get('panel_captions')
              else 'Captions are simple lines for each feeling. Make a new AI reflection to get captions written about your day.')
        self.status=tk.StringVar(value=hint)
        footer=tk.Frame(self.window,bg=BG,padx=22,pady=12)
        footer.pack(side='bottom',fill='x')
        label(footer,textvariable=self.status,muted=True,wraplength=700,justify='left').pack(fill='x',pady=(0,8))
        button(footer,'Save picture (PNG)',self.export,primary=True).pack(fill='x')
        scroll=ScrollFrame(self.window);scroll.pack(fill='both',expand=True)
        body=tk.Frame(scroll.content,bg=BG,padx=22,pady=18);body.pack(fill='both',expand=True)
        top=tk.Frame(body,bg=BG);top.pack(fill='x')
        label(top,'My day in pictures',size=22,bold=True).pack(side='left')
        combo=ttk.Combobox(top,textvariable=self.format,state='readonly',width=25,
                           values=['Portrait · 1080 × 1350','Story · 1080 × 1920'])
        combo.pack(side='right');combo.bind('<<ComboboxSelected>>',lambda _:self.redraw())
        label(body,'Your check-ins split into up to four parts of the day, each drawn with the MOODI character for how you felt. '
                   'Check the captions before sharing: they may mention things from your notes.',
              muted=True,wraplength=680,justify='left').pack(anchor='w',pady=(8,12))
        self.preview=tk.Label(body,bg=BG)
        self.preview.pack(pady=8)
        self.redraw();scroll.bind_children()

    def redraw(self):
        from PIL import Image
        self.image=render_comic(self.day,self.entries,self.report,self.format.get().startswith('Story'))
        width=min(pixels(self.window,520),1000)
        preview=self.image.resize((width,round(self.image.height*width/self.image.width)),Image.Resampling.LANCZOS)
        self.photo=self.ImageTk.PhotoImage(preview,master=self.window)
        self.preview.configure(image=self.photo)

    def export(self):
        path=filedialog.asksaveasfilename(parent=self.window,title='Save your day as a picture',defaultextension='.png',
              initialfile=f'moodi-comic-{self.day}.png',filetypes=[('PNG image','*.png')])
        if path:
            try:
                self.image.save(path,format='PNG')
                self.status.set(f'Saved {Path(path).name}.')
            except OSError as error:
                messagebox.showerror('Could not save picture',str(error),parent=self.window)
