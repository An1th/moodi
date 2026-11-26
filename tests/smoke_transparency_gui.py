"""Verify the native desktop surfaces expose only the character silhouette."""
from pathlib import Path
import ctypes
import sys
import tempfile
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import os;os.environ.setdefault("MOODI_NO_UPDATE_CHECK","1")      # tests never ask GitHub
from moodi.app import App
from moodi.core import Store, MOODS
from moodi.companion import Rectangle


def main():
    errors=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk();root.report_callback_exception=lambda *args:errors.append(args)
        app=App(root,Store(Path(tmp)),start_prompt=False);c=app.companion;app.companion.stay=False  # these tests check the walk-away behaviour
        try:
            c.walk_duration_ms=0;c.ask();root.update();c.destroy_bubble()
            assert not c.character.halo and c.character.shadow
            assert c.character.has_shadow(),'The ground shadow must be drawn'
            assert c.character.render=='image','Companion must use cached image frames'
            assert int(c.character.cget('borderwidth'))==0
            assert int(c.character.cget('highlightthickness'))==0
            if not c.shape.display:
                assert sys.platform=='win32' and root.attributes('-transparentcolor')
                print('Windows color transparency configured; verify visually on Windows.');return
            query=c.shape.ext.XShapeGetRectangles
            query.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int)]
            query.restype=ctypes.POINTER(Rectangle)
            c.shape.x11.XFree.argtypes=[ctypes.c_void_p]
            signatures=set()
            for mood in MOODS:
                c.character.set_mood(mood)
                c.character.set_walking(True,-1)
                for phase in (0,.8,1.6):
                    c.character.phase=phase;c.character.draw()
                    width=c.character.winfo_width();height=c.character.winfo_height()
                    surfaces=[]
                    native_ids=c.shape.native_windows()
                    assert len(native_ids)>=2,'Tk client and its outer wrapper must both be found'
                    for window_id in native_ids:
                        count=ctypes.c_int();order=ctypes.c_int()
                        native=query(c.shape.display,window_id,0,ctypes.byref(count),ctypes.byref(order))
                        rects=[(r.x,r.y,r.width,r.height) for r in native[:count.value]]
                        c.shape.x11.XFree(native)
                        assert len(rects)>1
                        area=sum(w*h for x,y,w,h in rects)
                        assert 0<area<width*height*.5,'A filled rectangular background must not remain'
                        for px,py in ((0,0),(width-1,0),(0,height-1),(width-1,height-1),(width//2,5)):
                            assert not any(x<=px<x+w and y<=py<y+h for x,y,w,h in rects)
                        surfaces.append(rects)
                    assert all(rows==surfaces[0] for rows in surfaces),'Client and wrapper must use the same silhouette'
                    signatures.add(tuple(surfaces[0]))
                    expected=sum(w*h for x,y,w,h in c.character.mask_rects)
                    assert sum(w*h for x,y,w,h in surfaces[0])==expected,'Window outline must match the drawn pixels exactly'
            assert len(signatures)>7,'The native mask must change with the walking frames'
            assert not errors,errors
            print('Transparency passed: no border/halo, client + outer wrapper clipped (found via X tree), ground shadow kept, transparent corners, 24 mood/walking-frame masks, no rectangular background.')
        finally:app.quit()

if __name__=='__main__':main()
