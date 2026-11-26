"""MOODI must not fall back to a typewriter font when the one it asks for is missing."""
from pathlib import Path
import os
import sys
import tempfile
import tkinter as tk
from tkinter import font as tkfont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
import moodi.app as app_module
from moodi.app import App, TYPEWRITER, choose_font
from moodi.core import Store


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();app=App(root,Store(Path(tmp)),start_prompt=False);c=app.companion;app.companion.stay=False  # these tests check the walk-away behaviour
        try:
            families={name.lower() for name in tkfont.families(root)}
            chosen=app_module.FONT
            print('Font chosen:',chosen,'· proportional fonts on this computer:',
                  sorted(f for f in families if not any(w in f for w in TYPEWRITER))[:8],flush=True)
            assert chosen.lower() in families,'The font must be one this computer has'
            actual=tkfont.Font(root=root,family=chosen,size=10).actual('family').lower()
            assert not any(word in actual for word in TYPEWRITER),f'{chosen} shows as {actual}'
            narrow=tkfont.Font(root=root,family=chosen,size=10)
            assert narrow.measure('iiiiiiiiii')<narrow.measure('MMMMMMMMMM'),'Letters must have their own widths'
            # Every piece of text in the bubble uses it.
            c.walk_duration_ms=0;c.ask();root.update()
            def texts(widget):
                for child in widget.winfo_children():
                    if isinstance(child,(tk.Label,tk.Button,tk.Checkbutton,tk.Text,tk.Entry)):yield child
                    yield from texts(child)
            for widget in texts(c.bubble):
                shown=tkfont.Font(root=root,font=widget.cget('font')).actual('family').lower()
                assert not any(word in shown for word in TYPEWRITER),(widget,shown)
            import moodi.companion as companion_module
            assert tkfont.nametofont('TkDefaultFont').actual('family').lower()==actual
            # A name the computer does not have is skipped; MOODI_FONT is honoured when it exists.
            os.environ['MOODI_FONT']='No Such Font 123';assert choose_font(root)==chosen
            other=next((f for f in sorted(families) if f!=chosen.lower() and not any(w in f for w in TYPEWRITER)
                        and tkfont.Font(root=root,family=f,size=10).actual('family').lower()==f),None)
            if other:
                os.environ['MOODI_FONT']=other;assert choose_font(root).lower()==other
            del os.environ['MOODI_FONT'];choose_font(root)
            print('Font passed: a proportional font this computer has, used across the bubble, override respected.')
        finally:app.quit()

if __name__=='__main__':main()
