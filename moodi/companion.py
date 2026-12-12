"""Small, draggable desktop companion with an optional speech bubble."""
import ctypes
import ctypes.util
import math
import random
import re
import sqlite3
import sys
import time
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox
from .core import MOODS
from . import words
from . import friends
from . import assistant
from .characters import Character, ACTION_MS, FACES, FACE_NAMES, MOOD_FACE, INK as HEART_INK, ease, opaque_rectangles, pillow_available

EDGE='#3d3548'


class Rectangle(ctypes.Structure):
    _fields_=[('x',ctypes.c_short),('y',ctypes.c_short),('width',ctypes.c_ushort),('height',ctypes.c_ushort)]


class Visual(ctypes.Structure):
    """The start of Xlib's Visual: enough to check how the screen stores colours."""
    _fields_=[('ext_data',ctypes.c_void_p),('visualid',ctypes.c_ulong),('kind',ctypes.c_int),
              ('red_mask',ctypes.c_ulong),('green_mask',ctypes.c_ulong),('blue_mask',ctypes.c_ulong)]


class XImage(ctypes.Structure):
    """The start of Xlib's XImage: the picture size and where its pixels are."""
    _fields_=[('width',ctypes.c_int),('height',ctypes.c_int),('xoffset',ctypes.c_int),('format',ctypes.c_int),
              ('data',ctypes.c_void_p),('byte_order',ctypes.c_int),('bitmap_unit',ctypes.c_int),
              ('bitmap_bit_order',ctypes.c_int),('bitmap_pad',ctypes.c_int),('depth',ctypes.c_int),
              ('bytes_per_line',ctypes.c_int),('bits_per_pixel',ctypes.c_int)]

# The face MOODI makes when it drops by with kind words for a feeling (0.24).
WORDS_FACE = {'sadness': 'hopeful', 'demotivated': 'hopeful', 'fear': 'hopeful', 'anxiety': 'relaxed',
              'anger': 'relaxed', 'sleepy': 'sleepy', 'unproductive': 'determined', 'motivated': 'excited',
              'productive': 'proud', 'calm': 'relaxed', 'joy': 'happy', 'disgust': 'cheeky'}
# Faces MOODI pulls now and then by itself, while it waits.
# Friendly words for reminders (0.28).
SOON_HEADS = ("Hey there! Hope you're not too stressed about the deadline.",
              'Hi! Just me, checking in on your deadline.',
              'Hey you! How are you holding up?')
CHEERS = ('Keep going, you can do it!', "You've got this!", 'One step at a time. You can do it!',
          "Take a breath. You're doing great!")
DONE_WORDS = ('Yay, well done! You did it.', 'One less thing to carry today. Be proud of yourself.')
KISS_SECONDS = 2*60*60               # a flying kiss with hearts every two hours
IDLE_FACES = ('thinking', 'bored', 'cheeky', 'happy', 'shy', 'confused', 'hopeful', 'relaxed', 'proud', 'amazed')


def scan_rectangles(mask):
    """Convert an opaque 8-bit image mask into non-overlapping scanline rectangles."""
    result=[]
    width,height=mask.size
    data=mask.load()
    for y in range(height):
        start=None
        for x in range(width+1):
            opaque=x<width and bool(data[x,y])
            if opaque and start is None:start=x
            elif not opaque and start is not None:
                result.append((start,y,x-start,1));start=None
    return result


def load_library(name,fallback):
    """find_library can return None (e.g. conda/venv Pythons); try the soname too."""
    path=ctypes.util.find_library(name)
    try:return ctypes.CDLL(path or fallback)
    except OSError:return ctypes.CDLL(fallback)


ERROR_HANDLER=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)
_error_state={}


def install_error_filter(x11,display):
    """A window can vanish between two requests (for example while quitting).
    Xlib's default reaction to that is to end the program, so errors on MOODI's
    own shaping connection are ignored; all other errors go to the previous
    handler (Tk's) unchanged."""
    x11.XSetErrorHandler.restype=ctypes.c_void_p
    x11.XSetErrorHandler.argtypes=[ERROR_HANDLER]
    _error_state['displays']=_error_state.get('displays',set())|{display}
    if 'handler' in _error_state:return
    def handler(event_display,event):
        if event_display in _error_state['displays']:return 0
        previous=_error_state.get('previous')
        return previous(event_display,event) if previous else 0
    callback=ERROR_HANDLER(handler)
    old=x11.XSetErrorHandler(callback)
    _error_state['handler']=callback
    _error_state['previous']=ERROR_HANDLER(old) if old else None


def union_rectangles(first,second):
    """Merge two row-rectangle outlines into one that covers both."""
    rows={}
    for x,y,w,h in list(first)+list(second):
        rows.setdefault(y,[]).append((x,x+w))
    result=[]
    for y in sorted(rows):
        spans=sorted(rows[y]);start,end=spans[0]
        for a,b in spans[1:]:
            if a<=end:end=max(end,b)
            else:result.append((start,y,end-start,1));start,end=a,b
        result.append((start,y,end-start,1))
    return result


class WindowShape:
    """Only shapes MOODI's own window; never reads screen or other apps."""
    def __init__(self,window,canvas):
        self.window=window;self.canvas=canvas
        self.display=None;self.x11=None;self.ext=None
        self.mode='compact fallback'
        self.rectangle_count=0
        self.window_ids=[]
        self._arrays={};self._last_rects=None
        self.painter=None              # (X window, graphics context, XImage) for direct painting
        self.direct_paints=0
        if sys.platform=='win32':
            window.configure(bg='#ff00ff');canvas.configure(bg='#ff00ff')
            window.attributes('-transparentcolor','#ff00ff')
            self.mode='windows color transparency'
        elif sys.platform.startswith('linux'):
            try:
                x11=load_library('X11','libX11.so.6')
                ext=load_library('Xext','libXext.so.6')
                x11.XOpenDisplay.argtypes=[ctypes.c_char_p];x11.XOpenDisplay.restype=ctypes.c_void_p
                x11.XCloseDisplay.argtypes=[ctypes.c_void_p]
                x11.XFlush.argtypes=[ctypes.c_void_p]
                x11.XFree.argtypes=[ctypes.c_void_p]
                x11.XSync.argtypes=[ctypes.c_void_p,ctypes.c_int]
                x11.XSetWindowBackgroundPixmap.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong]
                x11.XGrabServer.argtypes=[ctypes.c_void_p];x11.XUngrabServer.argtypes=[ctypes.c_void_p]
                x11.XDefaultScreen.argtypes=[ctypes.c_void_p];x11.XDefaultScreen.restype=ctypes.c_int
                x11.XDefaultVisual.argtypes=[ctypes.c_void_p,ctypes.c_int];x11.XDefaultVisual.restype=ctypes.POINTER(Visual)
                x11.XDefaultDepth.argtypes=[ctypes.c_void_p,ctypes.c_int];x11.XDefaultDepth.restype=ctypes.c_int
                x11.XGetWindowAttributes.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_void_p]
                x11.XGetWindowAttributes.restype=ctypes.c_int
                x11.XCreateGC.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p]
                x11.XCreateGC.restype=ctypes.c_void_p
                x11.XFreeGC.argtypes=[ctypes.c_void_p,ctypes.c_void_p]
                x11.XCreateImage.argtypes=[ctypes.c_void_p,ctypes.POINTER(Visual),ctypes.c_uint,ctypes.c_int,ctypes.c_int,
                                           ctypes.c_void_p,ctypes.c_uint,ctypes.c_uint,ctypes.c_int,ctypes.c_int]
                x11.XCreateImage.restype=ctypes.POINTER(XImage)
                x11.XPutImage.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_void_p,ctypes.POINTER(XImage),ctypes.c_int,
                                        ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint,ctypes.c_uint]
                x11.XQueryTree.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_ulong),
                                         ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),ctypes.POINTER(ctypes.c_uint)]
                x11.XQueryTree.restype=ctypes.c_int
                ext.XShapeQueryExtension.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_int)]
                ext.XShapeQueryExtension.restype=ctypes.c_int
                ext.XShapeCombineRectangles.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,ctypes.c_int,ctypes.c_int,
                                                     ctypes.POINTER(Rectangle),ctypes.c_int,ctypes.c_int,ctypes.c_int]
                display=x11.XOpenDisplay(None)
                if display:install_error_filter(x11,display)
                if display:
                    event=ctypes.c_int();error=ctypes.c_int()
                    if ext.XShapeQueryExtension(display,ctypes.byref(event),ctypes.byref(error)):
                        self.x11=x11;self.ext=ext;self.display=display;self.mode='x11 shaped'
                    else:x11.XCloseDisplay(display)
            except (OSError,AttributeError,TypeError):
                pass
        self.window.bind('<Destroy>',self.destroy,add='+')

    def plain_frame(self,window):
        """Ask the window manager for no title bar or border on a normal window."""
        if not self.display:return
        try:
            self.x11.XInternAtom.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int]
            self.x11.XInternAtom.restype=ctypes.c_ulong
            self.x11.XChangeProperty.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_int,
                                               ctypes.c_int,ctypes.c_void_p,ctypes.c_int]
            atom=self.x11.XInternAtom(self.display,b'_MOTIF_WM_HINTS',0)
            hints=(ctypes.c_long*5)(2,0,0,0,0)               # "decorations" field given, and it is none
            self.x11.XSync(self.display,0)
            for window_id in self.native_windows(window.winfo_id()):
                self.x11.XChangeProperty(self.display,window_id,atom,atom,32,0,hints,5)
            self.x11.XSync(self.display,0)
        except (OSError,AttributeError,TypeError,ValueError,tk.TclError):
            pass

    def native_windows(self,start=None):
        """Every X window between MOODI's Tk client window and the desktop root.

        Tk wraps each toplevel in an extra, unshaped "wrapper" window, and
        `wm frame` can return the client id itself (it does for Tk 9), so the
        wrapper was never clipped. That wrapper is the square box people saw.
        Walk up the real X tree instead and clip every level."""
        ids=[];window=start or self.window.winfo_id()
        for _ in range(6):
            ids.append(window)
            root=ctypes.c_ulong();parent=ctypes.c_ulong()
            children=ctypes.POINTER(ctypes.c_ulong)();count=ctypes.c_uint()
            if not self.x11.XQueryTree(self.display,window,ctypes.byref(root),ctypes.byref(parent),
                                       ctypes.byref(children),ctypes.byref(count)):break
            if children:self.x11.XFree(children)
            if not parent.value or parent.value==root.value:break
            window=parent.value
        return ids

    def native_array(self,rectangles):
        key=id(rectangles)
        array=self._arrays.get(key)
        if array is None or array[0] is not rectangles:
            if len(self._arrays)>400:self._arrays.clear()
            array=self._arrays[key]=(rectangles,(Rectangle*len(rectangles))(*(Rectangle(*r) for r in rectangles)))
        return array[1]

    def set_shape(self,rectangles,kinds=(0,2)):
        native=self.native_array(rectangles)
        for window_id in self.window_ids:
            for kind in kinds:
                self.ext.XShapeCombineRectangles(self.display,window_id,kind,0,0,native,len(native),0,0)

    def direct_painter(self,width,height):
        """Set up painting a frame straight into the canvas's X window.

        Only on the usual kind of screen (24-bit colour stored as blue, green,
        red, one spare byte); anything else keeps the slower Tk way."""
        target=self.canvas.winfo_id()
        if self.painter and self.painter[0]==target and (self.painter[2].contents.width,self.painter[2].contents.height)==(width,height):
            return self.painter
        if self.painter is False:return None
        try:
            screen=self.x11.XDefaultScreen(self.display)
            visual=self.x11.XDefaultVisual(self.display,screen);depth=self.x11.XDefaultDepth(self.display,screen)
            attributes=ctypes.create_string_buffer(512)
            self.x11.XSync(self.display,0)
            if not self.x11.XGetWindowAttributes(self.display,target,attributes):
                return None                               # the window is not there yet; try again next frame
            self.painter=False                            # from here on, a "no" is final
            window_depth=ctypes.c_int.from_buffer(attributes,20).value
            window_visual=ctypes.c_void_p.from_buffer(attributes,24).value
            usual=(depth==24 and window_depth==24 and window_visual==ctypes.addressof(visual.contents)
                   and (visual.contents.red_mask,visual.contents.green_mask,visual.contents.blue_mask)==(0xff0000,0xff00,0xff)
                   and sys.byteorder=='little')
            if not usual:return None
            image=self.x11.XCreateImage(self.display,visual,24,2,0,None,width,height,32,0)
            if not image:return None
            if image.contents.bits_per_pixel!=32 or image.contents.byte_order!=0 or image.contents.bytes_per_line!=width*4:
                return None
            context=self.x11.XCreateGC(self.display,target,0,None)
            if not context:return None
            self.painter=(target,context,image)
        except (OSError,AttributeError,TypeError,ValueError):
            self.painter=False
            return None
        return self.painter

    def apply_direct(self,rectangles,pixels,width,height):
        """Change the outline and paint the new frame as one step.

        The X server is held for these few requests, so nothing else (the
        desktop's compositor above all) can look at the window half-way: it
        sees the old frame, then the complete new one. This is what removes
        the flicker and the dark flashes while the character moves."""
        painter=self.direct_painter(width,height)
        if not painter or len(pixels)!=width*height*4:return False
        target,context,image=painter
        self._pixels=pixels                                   # keep the bytes alive while X reads them
        image.contents.data=ctypes.cast(ctypes.c_char_p(pixels),ctypes.c_void_p)
        self.x11.XGrabServer(self.display)
        try:
            self.set_shape(rectangles)
            self.x11.XPutImage(self.display,target,context,image,0,0,0,0,width,height)
        finally:
            self.x11.XUngrabServer(self.display)
            self.x11.XFlush(self.display)
        image.contents.data=None
        self.direct_paints+=1
        return True

    def apply(self,force=False):
        if not self.display or not self.window.winfo_exists():return
        width=self.canvas.winfo_width();height=self.canvas.winfo_height()
        if width<2 or height<2:return
        rectangles=getattr(self.canvas,'mask_rects',None)
        image_mode=rectangles is not None
        if image_mode:
            if rectangles is self._last_rects and not force:return
        else:
            rectangles=self.estimate_rectangles(width,height)
        if not rectangles:return
        pixels=getattr(self.canvas,'frame_pixels',None) if image_mode else None
        if pixels:
            if force or not self.window_ids:
                self.window_ids=self.native_windows()
                for window_id in self.window_ids:
                    self.x11.XSetWindowBackgroundPixmap(self.display,window_id,0)
                self.x11.XSetWindowBackgroundPixmap(self.display,self.canvas.winfo_id(),0)
            if self.apply_direct(rectangles,pixels,width,height):
                self._last_rects=rectangles
                self.rectangle_count=len(rectangles)
                return
        if force or not self.window_ids:
            self.window_ids=self.native_windows()
            # Tell the X server never to fill these windows with a background
            # colour by itself. Otherwise every pixel that joins the outline is
            # first painted in that colour, which showed as dark flashes around
            # the moving character. Tk still paints the picture as usual.
            for window_id in self.window_ids:
                self.x11.XSetWindowBackgroundPixmap(self.display,window_id,0)
        previous=self._last_rects
        if image_mode and previous is not None and not force:
            # Fallback for unusual screens, where Tk has to do the painting.
            # Nothing can be painted outside a window's outline, so the outline
            # has to grow before the new picture and shrink after it:
            # 1. widen the outline to cover both the old and new frame,
            self.set_shape(union_rectangles(previous,rectangles),(0,))
            self.x11.XSync(self.display,0)
            # 2. paint the new frame and make sure the server has drawn it
            #    (winfo_pointerxy is a round trip on Tk's own connection),
            self.canvas.update_idletasks()
            self.canvas.winfo_pointerxy()
        # 3. then cut the outline down to the new frame.
        self.set_shape(rectangles)
        self.x11.XFlush(self.display)
        self._last_rects=rectangles
        self.rectangle_count=len(rectangles)

    def estimate_rectangles(self,width,height):
        """Canvas-mode fallback: rebuild the outline from the canvas shapes."""
        try:
            from PIL import Image,ImageDraw,ImageFilter
            mask=Image.new('L',(width,height),0);draw=ImageDraw.Draw(mask)
            for item in self.canvas.find_all():
                coords=self.canvas.coords(item);kind=self.canvas.type(item)
                if kind=='oval':draw.ellipse(coords,fill=255)
                elif kind=='polygon':draw.polygon(list(zip(coords[::2],coords[1::2])),fill=255)
                elif kind=='line':draw.line(list(zip(coords[::2],coords[1::2])),fill=255,width=max(1,math.ceil(float(self.canvas.itemcget(item,'width')))))
            return scan_rectangles(mask.filter(ImageFilter.MinFilter(3)))
        except ImportError:
            rectangles=[]
            for y in range(height):
                ry=(y-height/2)/(height*.48)
                if abs(ry)<=1:
                    rx=width*.48*math.sqrt(1-ry*ry)
                    start=max(0,int(width/2-rx));end=min(width,math.ceil(width/2+rx))
                    if end>start:rectangles.append((start,y,end-start,1))
            return rectangles

    def destroy(self,event):
        if event.widget is self.window and self.display:
            self.painter=False
            self.x11.XCloseDisplay(self.display);self.display=None


def heart_image(size,color):
    """A small heart with an ink outline and a highlight, as a Pillow image."""
    from PIL import Image,ImageDraw
    big=size*4
    image=Image.new('RGBA',(big,big),(0,0,0,0));draw=ImageDraw.Draw(image)
    points=[]
    for i in range(60):
        t=2*math.pi*i/60
        x=16*math.sin(t)**3
        y=-(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))
        points.append((big/2+x*big/40,big*.47+y*big/40))
    edge=max(2,big//11)
    draw.polygon(points,fill=color)
    draw.line(points+points[:2],fill=HEART_INK,width=edge,joint='curve')
    draw.ellipse((big*.27,big*.25,big*.41,big*.37),fill='#ffffff')
    image=image.resize((size,size),getattr(Image,'Resampling',Image).LANCZOS)
    image.putalpha(image.getchannel('A').point(lambda a:255 if a>=128 else 0))
    return image


def chip_image(size):
    """The small icon a minimised pop-up turns into: a speech bubble with three dots."""
    from PIL import Image,ImageDraw
    big=size*4
    image=Image.new('RGBA',(big,big),(0,0,0,0));draw=ImageDraw.Draw(image)
    edge=max(3,big//14)
    box=(edge,edge,big-edge,big*.78)
    draw.polygon([(big*.24,big*.7),(big*.2,big-edge),(big*.48,big*.74)],fill='#ffffff',outline=HEART_INK)
    draw.rounded_rectangle(box,radius=big*.22,fill='#ffffff',outline=HEART_INK,width=edge)
    draw.polygon([(big*.26,big*.7),(big*.23,big-edge*2.2),(big*.45,big*.72)],fill='#ffffff')
    for k in range(3):
        cx=big*(.3+.2*k);cy=big*.43;r=big*.065
        draw.ellipse((cx-r,cy-r,cx+r,cy+r),fill='#796098')
    image=image.resize((size,size),getattr(Image,'Resampling',Image).LANCZOS)
    image.putalpha(image.getchannel('A').point(lambda a:255 if a>=128 else 0))
    return image


class Sticker(tk.Canvas):
    """A tiny picture in its own see-through window (one floating heart)."""
    def __init__(self,root,image):
        from PIL import ImageTk
        self.window=tk.Toplevel(root)
        self.window.withdraw();self.window.overrideredirect(True)
        self.window.configure(bg=EDGE)
        try:self.window.attributes('-topmost',True)
        except tk.TclError:pass
        width,height=image.size
        super().__init__(self.window,width=width,height=height,bg=EDGE,highlightthickness=0,borderwidth=0)
        self.pack()
        self.photo=ImageTk.PhotoImage(image,master=self)
        self.create_image(0,0,image=self.photo,anchor='nw')
        self.mask_rects=opaque_rectangles(image.getchannel('A'))
        self.frame_pixels=image.tobytes('raw','BGRA')
        self.shape=WindowShape(self.window,self)
        self.ready=False

    def show(self,x,y):
        if not self.ready:
            # First showing: take shape off-screen, so no square is ever seen.
            self.window.geometry('+-300+-300')
            self.window.deiconify();self.window.update_idletasks()
            self.shape.apply(force=True);self.window.update_idletasks()
            self.ready=True
        self.window.geometry(f'+{x}+{y}')
        self.window.lift()

    def park(self):
        """Wait off-screen, still drawn, so the next showing is instant."""
        self.fade(1)
        if self.ready:self.window.geometry('+-300+-300')

    def fade(self,amount):
        try:self.window.attributes('-alpha',max(.05,min(1,amount)))
        except tk.TclError:pass


class Hearts:
    """Hearts that float up from the character, each in its own small window.

    The windows never change outline while they move, so they cannot flicker."""
    COLORS=('#ff6b8e','#ff8fb0','#f0506e','#ff7aa2')
    LIMIT=9

    def __init__(self,companion):
        from .app import pixels
        self.companion=companion;self.root=companion.root
        self.sizes=[pixels(self.root,v) for v in (22,28,34)]
        self.free=[];self.active=[];self.timer=None;self.count=0

    def sticker(self):
        if self.free:return self.free.pop()
        if self.count>=self.LIMIT:return None
        index=self.count;self.count+=1
        return Sticker(self.root,heart_image(self.sizes[index%len(self.sizes)],self.COLORS[index%len(self.COLORS)]))

    def burst(self,count=6):
        if self.companion.app.closed or not pillow_available() or not self.root.winfo_viewable():return
        size=self.companion.character.size
        left=self.root.winfo_x();top=self.root.winfo_y()
        now=time.monotonic()
        for index in range(count):
            sticker=self.sticker()
            if sticker is None:break
            half=sticker.winfo_reqwidth()//2
            self.active.append(dict(sticker=sticker,start=now+index*.11+random.uniform(0,.06),
                life=random.uniform(1.5,2.1),x=left+size*random.uniform(.3,.7)-half,y=top+size*random.uniform(.3,.42)-half,
                rise=size*random.uniform(.7,1.15),drift=size*random.uniform(-.28,.28),
                sway=size*random.uniform(.03,.07),turn=random.uniform(0,6.3),shown=False))
        if self.timer is None:self.step()

    def step(self):
        self.timer=None
        if self.companion.app.closed:return
        now=time.monotonic()
        for heart in list(self.active):
            t=(now-heart['start'])/heart['life']
            if t<0:continue
            sticker=heart['sticker']
            if t>=1:
                sticker.park()
                self.active.remove(heart);self.free.append(sticker);continue
            lifted=1-(1-t)**2                              # quick at first, slowing as it rises
            x=round(heart['x']+heart['drift']*t+heart['sway']*math.sin(heart['turn']+t*7))
            y=round(heart['y']-heart['rise']*lifted)
            sticker.fade(1 if t<.6 else 1-(t-.6)/.4)
            if heart['shown']:sticker.window.geometry(f'+{x}+{max(-60,y)}')
            else:
                sticker.show(x,max(-60,y));heart['shown']=True
        if self.active:self.timer=self.root.after(16,self.step)

    def clear(self):
        if self.timer:self.root.after_cancel(self.timer);self.timer=None
        for heart in self.active:
            heart['sticker'].park();self.free.append(heart['sticker'])
        self.active=[]


class Companion:
    def __init__(self,app):
        from .app import BG, INK, MUTED, FONT, pixels
        self.app=app;self.root=app.root
        self.bubble=None;self.bubble_mode=None
        self.state='away'
        self.motion_timer=None
        self.depart_timer=None
        self.walk_duration_ms=1700
        self.acknowledgement_ms=1400
        self.arrival_kind='checkin'
        self.hidden_timer=None;self.drag=None;self.moved=False
        self.click_timer=None
        self.update_box=None           # the small "quick update" text box in the bubble
        self.bubble_typing=False       # the bubble has become a normal window that takes the keyboard
        self.draft=''                  # words typed there but not saved yet
        self.visiting=False            # dropped by to play, no question to ask
        self.routine=0                 # changes whenever a running routine is cancelled
        self.heart_timer=None
        self.last_words={}             # the last line said for each feeling, so the next one differs
        self.said=('','')              # what the bubble says on this visit: (main line, second line)
        self.reply=None                # on a friend's visit: who sent it, so the bubble can answer
        self.filed=''                  # how the last quick update was sorted ("Filed as 1 to-do and a note.")
        self.mail=[]                   # friends' hi, hearts and requests waiting until MOODI is free
        self.words_ms=14000            # how long the kind words stay up
        self.next_visit=0
        self.plan_visit()
        # Staying on screen (0.21): MOODI stays near its spot between check-ins and lives there.
        self.stay=bool(app.settings.get('stay_on_screen',True))
        self.minimized=False           # the pop-up is tucked away behind a small icon above MOODI
        self.chip=None                 # that small icon
        self.life_timer=None
        self.next_idle=time.monotonic()+random.uniform(30,60)
        self.wake_at=None              # when a rest ends by itself
        self.rest_since=None           # when the current rest began
        self.rest_seconds=30           # a rest lasts at least this long (the pointer does not end it sooner)
        self.kiss_seconds=KISS_SECONDS
        # Playing with the pointer like a little kid (0.29): tickles on the belly, and catch.
        self.belly_since=None          # when the pointer came onto the belly
        self.near_since=None           # when the pointer started lingering near MOODI
        self.catch_after=1.5           # seconds of lingering before MOODI tries to catch it
        self.game_rest=12              # seconds between two games of catch
        self.chase_seconds=8           # MOODI gives up after this long
        self.last_game=0
        self.chasing=False
        self.chase_home=None
        self.chase_tries=0
        self.chase_turn_dir=None
        self.chase_last=0
        self.go_home_after=False       # a game was cut short by a pop-up: walk home once it closes
        self.reach=1.5                 # how far above its head MOODI can catch, in MOODI heights
        self.tickled=False             # giggled for this touch already (0.29.1: one giggle per touch)
        self.belly_left=None
        self.last_tickle=0
        self.next_kiss=time.monotonic()+self.kiss_seconds
        self.pointer_far=True          # the pointer was far away (so its return earns a wave)
        self.last_wave=0
        self.hover_since=None          # when the pointer came to rest on MOODI (a shy smile after a moment)
        self.last_shy=0
        self.chosen=tk.StringVar(value='')
        self.pressure=tk.StringVar(value='')
        self.intensity=tk.StringVar(value='3')
        self.status=tk.StringVar()
        self.drag_threshold=pixels(self.root,4)
        size=min(pixels(self.root,190),self.root.winfo_screenheight()//3)
        self.root.withdraw()
        self.root.overrideredirect(True)
        # Behind the character: a dark ink colour, so if a compositor ever shows
        # an edge pixel a frame early it reads as outline, not a pale flash.
        self.root.configure(bg=EDGE)
        self.root.geometry(f'{size}x{size}+{-size}+{max(0,self.root.winfo_screenheight()-size-62)}')
        self.character=Character(self.root,size=size,bg=EDGE,halo=False,shadow=True,render='image')
        self.character.pack()
        self.character.configure(cursor='hand2',takefocus=True)
        self.shape=WindowShape(self.root,self.character)
        self.character.on_frame=self.shape.apply
        self.root.after_idle(lambda:self.shape.apply(force=True))
        self.root.bind('<Map>',lambda event:self.root.after_idle(lambda:self.shape.apply(force=True)) if event.widget is self.root else None,add='+')
        self.character.bind('<ButtonPress-1>',self.drag_start)
        self.character.bind('<B1-Motion>',self.drag_motion)
        self.character.bind('<ButtonRelease-1>',self.drag_end)
        self.character.bind('<Double-Button-1>',self.pet)
        self.character.bind('<Button-3>',self.show_menu)
        self.character.bind('<Return>',lambda _:self.ask())
        self.character.bind('<space>',lambda _:self.ask())
        self.character.bind('<Shift-F10>',self.show_menu)
        self.root.bind('<Configure>',lambda _:self.reposition_bubble())
        self.menu=tk.Menu(self.root,tearoff=False,font=(FONT,10))
        self.menu.add_command(label='How am I feeling?',command=self.ask)
        play=tk.Menu(self.menu,tearoff=False,font=(FONT,10))
        play.add_command(label='Dance',command=lambda:self.perform(['dance']))
        play.add_command(label='Jump',command=lambda:self.perform(['jump']))
        play.add_command(label='Send hearts',command=lambda:self.perform(['love']))
        play.add_command(label='Flying kiss',command=lambda:self.perform(['kiss']))
        play.add_command(label='The whole show',command=lambda:self.perform(['dance','jump','love','kiss']))
        play.add_separator()
        play.add_command(label='Meditate',command=lambda:self.rest('meditate',manual=True))
        play.add_command(label='Nap on a cloud',command=lambda:self.rest('cloud',manual=True))
        faces=tk.Menu(play,tearoff=False,font=(FONT,10))
        for name in FACES:
            faces.add_command(label=FACE_NAMES[name],command=lambda name=name:self.make_face(name))
        play.add_cascade(label='Faces',menu=faces)
        self.menu.add_cascade(label='Play',menu=play)
        self.friends_menu=tk.Menu(self.menu,tearoff=False,font=(FONT,10),postcommand=self.fill_friends_menu)
        self.menu.add_cascade(label='Friends',menu=self.friends_menu)
        self.menu.add_command(label='Write an idea / progress',command=lambda:app.open_checkin(focus_idea=True))
        self.menu.add_command(label='To-do list',command=app.open_todos)
        self.menu.add_command(label='Weekly report',command=app.open_weekly)
        self.menu.add_command(label='My day & illustrated report',command=app.open_journal)
        self.menu.add_command(label='Settings',command=app.open_settings)
        self.menu.add_command(label='Ask MOODI…',command=app.open_ask)
        self.menu.add_command(label='Check for updates',command=lambda:app.check_updates(manual=True))
        self.menu.add_separator()
        self.menu.add_checkbutton(label='Pause automatic prompts',variable=app.paused_var,command=app.toggle_pause)
        self.menu.add_checkbutton(label='Drop by with kind words every 20 minutes',variable=app.visits_var,command=app.toggle_visits)
        self.menu.add_checkbutton(label='Flying kisses every 2 hours',variable=app.kisses_var,command=app.toggle_kisses)
        self.menu.add_checkbutton(label='Play with the pointer (wave, tickles, catch)',variable=app.play_var,
                                  command=app.toggle_pointer_play)
        self.menu.add_checkbutton(label='Stay on screen',variable=app.stay_var,command=app.toggle_stay)
        self.menu.add_command(label='Walk away for 10 minutes',command=self.hide_temporarily)
        self.menu.add_command(label='Return to bottom-left corner',command=self.reset_position)
        self.menu.add_separator()
        self.menu.add_command(label='Quit MOODI',command=app.quit)
        self.hearts=Hearts(self)
        self.character.stop_animation()
        self.life_timer=self.root.after(500,self.life)

    def drag_start(self,event):
        if self.state!='present':return
        self.cancel_departure()
        self.character.focus_set()
        self.drag=(event.x_root,event.y_root,self.root.winfo_x(),self.root.winfo_y())
        self.moved=False

    def drag_motion(self,event):
        if not self.drag:return
        dx=event.x_root-self.drag[0];dy=event.y_root-self.drag[1]
        if abs(dx)+abs(dy)>self.drag_threshold:
            if not self.moved and not self.character.lying():self.make_face('surprised',30)
            self.moved=True
        if self.moved:
            x=max(0,min(self.root.winfo_screenwidth()-self.root.winfo_width(),self.drag[2]+dx))
            y=max(0,min(self.root.winfo_screenheight()-self.root.winfo_height(),self.drag[3]+dy))
            self.root.geometry(f'+{x}+{y}')
            self.reposition_bubble()

    def drag_end(self,event):
        if self.drag and self.moved and not self.character.lying():self.make_face('happy',2.5)
        if self.drag and not self.moved:
            # Wait a moment: a second click turns this into a double-click.
            self.cancel_click()
            self.click_timer=self.root.after(240,self.click)
        self.drag=None

    def cancel_click(self):
        if self.click_timer:
            self.root.after_cancel(self.click_timer);self.click_timer=None

    def click(self):
        self.click_timer=None
        if self.app.closed:return
        if self.minimized:self.restore_bubble();return
        if self.character.lying():self.wake();return
        if self.bubble and self.bubble.winfo_exists() and self.bubble.winfo_viewable():self.dismiss()
        else:self.ask()

    def pet(self,event=None):
        """Double-click: a happy jump and a few hearts."""
        self.cancel_click();self.drag=None
        self.wake(lambda:(self.perform(['jump','love']),self.make_face('laughing',3.2)))

    def show_menu(self,event):
        x=getattr(event,'x_root',self.root.winfo_rootx())
        y=getattr(event,'y_root',self.root.winfo_rooty())
        try:self.menu.tk_popup(x,y)
        finally:self.menu.grab_release()

    def reset_position(self):
        self.stop_routine();self.visiting=False
        self.cancel_motion()
        self.character.set_walking(False)
        self.state='present'
        self.root.deiconify()
        self.root.geometry(f'+{self.home_x()}+{self.ground_y()}')
        self.reposition_bubble()

    def ground_y(self):
        """Window position that puts the feet near the bottom of the screen."""
        return max(0,self.root.winfo_screenheight()-self.character.size-62)

    def home_x(self):
        """Where the character stops: near the bottom-left corner."""
        from .app import pixels
        return pixels(self.root,60)

    def set_mood(self,mood):
        self.character.set_mood(mood)

    def quick_update(self):
        """The words in the bubble's text box (or typed earlier and not saved yet)."""
        if self.update_box and self.update_box.winfo_exists():
            self.draft=self.update_box.get('1.0','end').strip()
        return self.draft

    def destroy_bubble(self):
        self.quick_update()            # keep unsaved words for the next bubble
        if self.bubble and self.bubble.winfo_exists():self.bubble.destroy()
        self.bubble=None;self.bubble_mode=None;self.update_box=None;self.bubble_typing=False
        self.minimized=False;self.hide_chip()

    # ---- minimising the pop-up ----------------------------------------------------
    def minimize(self):
        """Tuck the pop-up away behind a small icon above MOODI. Nothing is lost:
        the choices and words in it stay as they were until it is opened again."""
        if not (self.bubble and self.bubble.winfo_exists()):return
        self.quick_update()
        self.bubble.withdraw();self.minimized=True
        self.show_chip()

    def restore_bubble(self):
        if not (self.bubble and self.bubble.winfo_exists()):
            self.minimized=False;self.hide_chip();return
        self.minimized=False;self.hide_chip()
        self.wake()
        self.bubble.deiconify();self.reposition_bubble();self.bubble.lift()

    def chip_position(self):
        size=self.character.size
        return self.root.winfo_x()+round(size*.66),self.root.winfo_y()+round(size*.04)

    def show_chip(self):
        if not pillow_available():return
        if self.chip is None:
            self.chip=Sticker(self.root,chip_image(max(28,round(self.character.size*.2))))
            self.chip.configure(cursor='hand2')
            self.chip.bind('<ButtonRelease-1>',lambda _:self.restore_bubble())
        self.chip.show(*self.chip_position())

    def hide_chip(self):
        if self.chip is not None:self.chip.park()

    def cheer(self):
        """A task was ticked off: a little hop and two hearts, if MOODI is here to see it."""
        if self.app.closed or self.state!='present' or self.character.walking:return
        if self.walk_duration_ms:self.character.play('hop')
        self.make_face('proud',3)
        self.hearts.burst(2)

    def type_in_bubble(self,target=None):
        """Give the keyboard to a text field in the bubble, because the user clicked in it.

        The bubble is a bare, borderless window, and on Linux such windows are
        never handed the keyboard. So on the first click it becomes a normal
        window (still asked to have no title bar), which can be typed into."""
        bubble,box=self.bubble,target or self.update_box
        if not (bubble and bubble.winfo_exists() and box and box.winfo_exists()):return
        if not self.bubble_typing and self.root.tk.call('tk','windowingsystem')=='x11':
            self.bubble_typing=True
            bubble.withdraw();bubble.overrideredirect(False)
            bubble.title('MOODI');bubble.protocol('WM_DELETE_WINDOW',self.dismiss)
            bubble.resizable(False,False)
            bubble.update_idletasks()
            self.shape.plain_frame(bubble)
            self.reposition_bubble();bubble.deiconify()
            try:bubble.attributes('-topmost',True)
            except tk.TclError:pass
            bubble.lift();bubble.update_idletasks()
        bubble.focus_force();box.focus_set()

    def cancel_departure(self):
        if self.depart_timer:
            self.root.after_cancel(self.depart_timer);self.depart_timer=None

    def cancel_motion(self):
        if self.motion_timer:
            self.root.after_cancel(self.motion_timer);self.motion_timer=None
        self.character.cancel_action()

    def gesture(self,name,on_done,duration_ms=None):
        """Play a short character action unless walking is switched to instant."""
        if not self.walk_duration_ms:
            on_done();return
        self.character.play(name,on_done,duration_ms)

    def walk_to(self,target,on_done,run=False):
        self.cancel_motion()
        start=self.root.winfo_x()
        direction=-1 if target<start else 1
        self.character.set_walking(True,direction,run=run)
        started=time.monotonic()
        # Each feeling walks at its own pace (Sadness and Sleepy take their time).
        duration=self.walk_duration_ms/1000*self.character.walk_speed()
        if run and duration:
            # Running covers ground at a steady speed, however far it is.
            speed=self.character.size*3.4/math.sqrt(self.character.walk_speed())
            duration=max(.45,abs(target-start)/speed)
        last=[start]
        def step():
            self.motion_timer=None
            if self.app.closed:return
            fraction=min(1,(time.monotonic()-started)/duration) if duration else 1
            # Ease in and out: start slowly, cruise, slow down before stopping.
            eased=.45*fraction+.55*fraction*fraction*(3-2*fraction)
            x=round(start+(target-start)*eased)
            self.root.geometry(f'+{x}+{self.walk_y}')
            self.character.advance(x-last[0]);last[0]=x
            if fraction<1:
                self.motion_timer=self.root.after(16,step)
            else:
                self.character.set_walking(False,direction)
                on_done()
        step()

    # ---- playing: dance, jump, hearts, and dropping by between check-ins ----
    def plan_visit(self):
        """MOODI drops by with kind words every 20 minutes (counted from the last check-in or visit)."""
        self.next_visit=time.monotonic()+words.VISIT_MINUTES*60

    def choose_words(self):
        """What to say on this visit: a line for how the user said they feel (for an hour
        after they said it), and the reminder to drink something."""
        mood=words.recent_feeling(self.app.store.latest())
        if not mood:return None,None,words.HYDRATE
        line=words.pick(mood,self.last_words.get(mood))
        self.last_words[mood]=line
        return mood,line,words.HYDRATE

    def visit_due(self):
        app=self.app
        here=self.state=='away' or (self.stay and self.state=='present' and self.bubble is None
                                     and not self.character.walking)
        return (app.settings.get('surprise_visits',True) and not app.settings['paused'] and here
                and app.checkin is None and self.hidden_timer is None and time.monotonic()>=self.next_visit
                and app.schedule.remaining()>60)

    def stop_routine(self):
        self.routine+=1
        if self.heart_timer:
            self.root.after_cancel(self.heart_timer);self.heart_timer=None
        self.character.cancel_action()

    def send_hearts(self,count=6):
        self.heart_timer=None
        self.hearts.burst(count)

    def run_acts(self,acts,on_done=None):
        """Play actions one after another ('dance', 'jump', 'love', 'wave', ...)."""
        self.stop_routine()
        token=self.routine
        acts=list(acts)
        def following():
            if token!=self.routine or self.app.closed:return
            if not acts:
                if on_done:on_done()
                return
            name=acts.pop(0)
            if name in ('love','kiss'):
                count=6 if name=='love' else 9
                if self.walk_duration_ms:
                    self.heart_timer=self.root.after(int(ACTION_MS[name]*(.34 if name=='love' else .45)),
                                                     lambda:self.send_hearts(count))
                else:self.send_hearts(count)
            self.gesture(name,following)
        following()

    def enter(self,target,arrived,run=False):
        """Come in from beyond the left edge of the screen, along the bottom."""
        size=self.character.size
        self.walk_y=self.ground_y()
        if self.state=='away':
            self.root.geometry(f'+{-size}+{self.walk_y}')
        self.state='entering'
        self.root.deiconify();self.root.lift();self.root.update_idletasks()
        self.root.after_idle(lambda:self.shape.apply(force=True))
        self.walk_to(target,arrived,run=run)

    def kind_words(self):
        """The 20-minute visit's words and the gesture that goes with them."""
        try:mood,line,reminder=self.choose_words()
        except (sqlite3.Error,OSError):mood,line,reminder=None,None,words.HYDRATE
        return (line or reminder,reminder if line else ''),words.gesture_for(mood),WORDS_FACE.get(mood,'happy')

    def make_face(self,name,seconds=4.5):
        """Show one of the faces for a while (only when MOODI is up and about)."""
        if not name or self.app.closed or self.character.walking:return
        if self.character.lying():
            self.wake(lambda:self.character.show_face(name,seconds))
        else:
            self.character.show_face(name,seconds)

    def visit(self,acts=None,said=None,act=None,reply=None,face=None):
        """Drop by without asking anything.

        With no acts given (the 20-minute visit): walk in, say a few kind words in a
        small bubble, stay a moment and walk off. With `said` and `act` (a friend's hi or
        hearts): the same, with those words. With acts (the Play menu): run in, perform
        them and run off."""
        if self.app.closed:return
        if self.state=='present' and self.stay and acts is None:
            # Already here: say the words where MOODI stands.
            if said is None:self.plan_visit()
            self.destroy_bubble()
            self.visiting=True
            if said is None:said,act,face=self.kind_words()
            self.said=said;self.reply=reply
            def speak_here():
                if self.app.closed or not self.visiting:return
                self._show_bubble('words')
                self.run_acts([act])
                self.make_face(face,6)
                if not self.waits_for_answer():self.depart_timer=self.root.after(self.words_ms,self.words_over)
            self.wake(speak_here)
            return
        if self.state!='away':return
        if said is None:self.plan_visit()
        self.destroy_bubble()
        self.visiting=True
        if acts is None:
            if said is None:said,act,face=self.kind_words()
            self.said=said;self.reply=reply
            mood_act=act;mood_face=face
            def spoken():
                if not self.visiting:
                    self.gesture('land',self.greet);return
                self.state='present'
                def speak():
                    if self.app.closed or not self.visiting:return
                    self._show_bubble('words')
                    self.run_acts([mood_act])
                    self.make_face(mood_face,6)
                    if not self.waits_for_answer():self.depart_timer=self.root.after(self.words_ms,self.words_over)
                self.gesture('land',speak)
            self.enter(self.home_x(),spoken)
            return
        room=max(0,self.root.winfo_screenwidth()//3-self.home_x()-self.character.size)
        target=self.home_x()+random.randint(0,room)
        def arrived():
            if not self.visiting:                    # a check-in was asked for on the way in
                self.gesture('land',self.greet);return
            self.state='present'
            self.run_acts(['land']+list(acts),self.visit_over)
        self.enter(target,arrived,run=True)

    def visit_over(self):
        if self.visiting and self.state=='present' and not self.bubble and not self.stay:
            self.leave(run=True)
        self.visiting=False

    def words_over(self):
        """The kind words have been up long enough: close them (and walk off, if MOODI does not stay)."""
        self.depart_timer=None
        if self.bubble_mode=='words' and self.state=='present':self.step_back()

    def perform(self,acts):
        """Play on request (menu or double-click)."""
        if self.app.closed:return
        if self.state=='away':
            self.visit(acts)
        elif self.state=='present':
            self.cancel_departure()
            leave_after=self.visiting
            self.wake(lambda:self.run_acts(acts,self.visit_over if leave_after else None))

    def greet(self):
        """Arrived for a check-in: wave hello while the bubble opens."""
        self.state='present'
        self._show_bubble(self.arrival_kind)
        if self.walk_duration_ms:self.character.play('wave')

    def ask(self,kind='checkin'):
        from .app import pixels
        if self.app.closed:return
        if kind=='checkin' and self.app.checkin:
            self.app.open_checkin();return
        self.cancel_departure()
        if self.hidden_timer:
            self.root.after_cancel(self.hidden_timer);self.hidden_timer=None
        self.arrival_kind=kind
        if kind=='checkin':self.plan_visit()           # the 20 minutes count from this check-in
        if self.visiting:
            # MOODI was only playing; now there is something to ask.
            self.visiting=False
            self.stop_routine()
        if self.state=='present':
            if self.minimized and self.bubble_mode==kind:
                self.restore_bubble();return
            self.wake();self._show_bubble(kind);return
        if self.state=='entering':return
        # Settle after the last step, then wave hello while the bubble opens.
        self.enter(self.home_x(),lambda:self.gesture('land',self.greet))

    def leave(self,run=False):
        self.character.resting=False
        self.cancel_departure()
        self.cancel_click()
        self.stop_routine();self.visiting=False
        self.destroy_bubble()
        if self.state=='away':
            self.root.withdraw();self.character.stop_animation();return
        if self.state=='exiting':return
        self.cancel_motion()
        self.state='exiting'
        self.walk_y=max(0,self.root.winfo_y())
        def gone():
            self.root.withdraw()
            self.state='away'
            self.character.stop_animation()
        # Wave goodbye, a little hop, turn to the side, then walk (or run) out to the left.
        self.character.set_walking(False,-1)
        leaving=lambda:self.gesture('turn',lambda:self.walk_to(-self.character.size,gone,run=run))
        self.gesture('wave',lambda:self.gesture('hop',leaving),duration_ms=800)

    def dismiss(self):
        if self.bubble_mode=='checkin':self.app.schedule.reset()
        self.step_back()
        self.app.refresh()

    def snooze(self):
        self.app.schedule.reset(minutes=10)
        self.app.message.set('A little space. I’ll ask again in 10 minutes.')
        self.step_back();self.app.refresh()
        self.make_face('tired',2.5)

    def hide_temporarily(self):
        """Walk off for ten minutes, even when MOODI normally stays on screen."""
        if self.bubble_mode=='checkin':self.app.schedule.reset()
        self.character.resting=False
        self.leave();self.app.refresh()
        if self.hidden_timer:self.root.after_cancel(self.hidden_timer)
        self.hidden_timer=self.root.after(600000,self.restore)

    # ---- staying on screen ----------------------------------------------------------
    def set_stay(self,stay):
        self.stay=bool(stay)
        if self.stay:
            self.arrive()
        elif self.state=='present' and not self.bubble:
            self.character.resting=False;self.leave()

    def step_back(self,run=False):
        """Done for now. MOODI closes the pop-up and stays where it is (or walks off,
        when "Stay on screen" is switched off)."""
        if not self.stay:
            self.leave(run);return
        self.cancel_departure();self.cancel_click()
        self.stop_routine();self.visiting=False
        self.destroy_bubble()
        if self.state=='away':
            self.arrive()

    def arrive(self):
        """Walk in and stay, with nothing to ask."""
        if self.app.closed or not self.stay or self.state!='away' or self.hidden_timer:return
        def settled():
            self.state='present'
            if self.walk_duration_ms:self.character.play('wave')
        self.enter(self.home_x(),lambda:self.gesture('land',settled))

    def rest(self,kind='lie',manual=False):
        """Rest for a while: lie down, nap on a floating cloud, or meditate."""
        if manual:
            if self.state!='present' or self.character.walking or self.bubble is not None and not self.minimized:return
            self.stop_routine()
            if self.character.lying():
                self.wake(lambda:self.rest(kind,manual=True));return
        elif self.character.lying() or self.character.action or self.character.walking:return
        self.character.show_face(None)
        self.rest_since=time.monotonic()
        self.wake_at=self.rest_since+random.uniform(self.rest_seconds,self.rest_seconds*2)
        self.character.lie_down(kind=kind)

    def wake(self,then=None):
        """Get up if lying down, then carry on."""
        self.wake_at=None
        if self.character.lying():
            self.character.wake_up(then)
        elif then:
            then()

    def life(self):
        """MOODI's life on screen, a few times a second: watch the pointer, now and then
        wave, rest or stretch, and get up again."""
        self.life_timer=None
        if self.app.closed:return
        try:
            self.live()
            if self.mail:self.deliver_mail()
        except tk.TclError:
            pass
        self.life_timer=self.root.after(120,self.life)

    def live(self):
        character=self.character
        if self.state!='present':
            character.gaze=None;return
        size=character.size
        x,y=self.root.winfo_pointerxy()
        dx=x-(self.root.winfo_rootx()+size*.5);dy=y-(self.root.winfo_rooty()+size*.45)
        step=lambda v:round(max(-1,min(1,v))*4)/4
        character.gaze=(step(dx/260),step(dy/260))
        if not self.stay:return
        now=time.monotonic();distance=math.hypot(dx,dy)
        bubble_open=self.bubble is not None and not self.minimized
        busy=character.action is not None or character.walking
        if self.chasing:return
        if character.resting:
            # A rest lasts a solid 30 seconds: the pointer passing by does not end it before then.
            settled=now-(self.rest_since or 0)>=self.rest_seconds
            playful=self.app.settings.get('pointer_play',True) and self.walk_duration_ms
            if playful and settled and not bubble_open and self.in_catch_zone(x,y,distance) \
                    and now-self.last_game>self.game_rest and not character.action:
                # The pointer lingering by a resting MOODI (after its 30 seconds): it wakes up to play.
                if self.near_since is None:self.near_since=now
                elif now-self.near_since>=self.catch_after:
                    self.near_since=None;self.wake(self.start_chase)
                    return
            elif not (playful and self.in_catch_zone(x,y,distance)):
                self.near_since=None
            if (self.wake_at and now>=self.wake_at) or (settled and distance<size*.6) or bubble_open:self.wake()
            self.pointer_far=distance>size*2.2
            return
        # Like a little kid (0.29): the pointer on its belly tickles.
        playful=self.app.settings.get('pointer_play',True) and self.walk_duration_ms
        rx=x-self.root.winfo_rootx();ry=y-self.root.winfo_rooty()
        if playful and not bubble_open and self.on_belly(rx,ry):
            self.hover_since=None;self.near_since=None;self.belly_left=None
            if not character.walking and character.action is None and not self.tickled:
                if self.belly_since is None:self.belly_since=now
                elif now-self.belly_since>.25 and now-self.last_tickle>=2:
                    # One giggle for each touch: to tickle again, move off the belly and back.
                    self.tickled=True;self.last_tickle=now
                    character.play('tickle',lambda:self.make_face('happy',2))
            return
        self.belly_since=None
        if self.tickled:
            if self.belly_left is None:self.belly_left=now
            elif now-self.belly_left>.4:self.tickled=False;self.belly_left=None
        if self.go_home_after and not busy and not bubble_open and self.chase_home is not None:
            self.go_home_after=False;self.walk_home()
            return
        # The pointer resting on MOODI for a moment: a shy smile (now and then). When playing,
        # the smile comes a little sooner, and then MOODI jumps up to catch the pointer.
        if distance<size*.45 and not busy and not bubble_open and not character.current_face():
            if self.hover_since is None:self.hover_since=now
            elif now-self.hover_since>(.7 if playful else 1.5) and now-self.last_shy>45:
                self.last_shy=now;self.make_face('shy',3)
        else:
            self.hover_since=None
        if busy or bubble_open:
            self.pointer_far=self.pointer_far and distance>size*2.2
            return
        # The pointer comes back near MOODI after being away: a little wave hello.
        if self.pointer_far and distance<size*1.1 and now-self.last_wave>(12 if playful else 60):
            self.last_wave=now;self.pointer_far=False
            if self.walk_duration_ms:
                character.play('wave',duration_ms=900)
                if playful and distance>size*.7:self.root.after(950,lambda:self.make_face('happy',2.5))
            return
        if distance>size*2.2:self.pointer_far=True
        # The pointer lingering close by: MOODI tries to catch it.
        if playful and self.in_catch_zone(x,y,distance) and now-self.last_game>self.game_rest:
            if self.near_since is None:self.near_since=now
            elif now-self.near_since>=self.catch_after and not (distance<size*.7 and character.current_face()):
                # (On MOODI itself, the shy smile comes first.)
                self.near_since=None;self.start_chase()
                return
        else:
            self.near_since=None
        if now>=self.next_idle:
            self.next_idle=now+random.uniform(40,90)
            choice=random.choices(('rest','cloud','meditate','wave','hop','stretch','face'),
                                  weights=(2,2,2,3,2,1,3))[0]
            if not self.walk_duration_ms:return
            if choice=='rest':self.rest('lie')
            elif choice=='cloud':self.rest('cloud')
            elif choice=='meditate':self.rest('meditate')
            elif choice=='face':self.make_face(random.choice(IDLE_FACES),4)
            elif choice=='wave':self.last_wave=now;character.play('wave',duration_ms=900)
            elif choice=='hop':character.play('hop')
            else:character.play('stretch')                      # a stretch, standing

    # ---- catch the pointer (0.29) ---------------------------------------------------------
    def on_belly(self,rx,ry):
        """Is the pointer (relative to MOODI's window) on its tummy?"""
        size=self.character.size
        return .36*size<=rx<=.64*size and .58*size<=ry<=.82*size

    def in_catch_zone(self,x,y,distance):
        """Close enough to MOODI to play catch: around it or on it (not on the belly, which
        tickles), up to as high as it can leap, and never down on the taskbar below it."""
        size=self.character.size
        top=self.root.winfo_rooty()
        if self.on_belly(x-self.root.winfo_rootx(),y-top):return False
        return distance<size*2.5 and top-size*self.reach<y<top+size*.85

    def start_chase(self):
        """The pointer has been lingering close by: MOODI runs after it, turning round as it
        changes direction, and leaps up to catch it."""
        if self.chasing or self.state!='present' or self.app.closed:return
        self.stop_routine();self.cancel_motion()
        self.chasing=True
        self.chase_started=self.chase_last=time.monotonic()
        if not self.go_home_after or self.chase_home is None:self.chase_home=self.root.winfo_x()
        self.go_home_after=False
        self.chase_tries=0;self.chase_turn_dir=None
        self.walk_y=self.ground_y()
        self.character.show_face('excited',1.2)
        self.character.play('hop',self.chase_step)          # "ready!"

    def chase_interrupted(self):
        return (self.app.closed or self.state!='present' or self.app.checkin is not None
                or (self.bubble is not None and not self.minimized)
                or any(m['kind'] in self.URGENT for m in self.mail))

    def chase_step(self):
        self.motion_timer=None
        if not self.chasing:return
        if self.chase_interrupted():
            self.end_chase(False,quiet=True);return
        ch=self.character;size=ch.size
        now=time.monotonic();dt=min(.05,max(0,now-self.chase_last));self.chase_last=now
        px,py=self.root.winfo_pointerxy()
        x=self.root.winfo_x()
        gone=(abs(px-(x+size/2))>size*7 or py<self.walk_y-size*2.2 or py>self.walk_y+size*1.1)
        if gone or now-self.chase_started>self.chase_seconds:
            self.end_chase(False);return
        target=max(0,min(self.root.winfo_screenwidth()-size,round(px-size/2)))
        dx=target-x
        if abs(dx)<=size*.12:
            if ch.walking:
                # Under the pointer: turn round to face it, then leap.
                ch.set_walking(False,ch.direction);self.chase_turn_dir=None
                ch.play('turnback',lambda:self.chase_step() if self.chasing else None)
                return
            self.leap();return
        direction=1 if dx>0 else -1
        if ch.walking and direction!=ch.direction:
            # The pointer went the other way: a full spin, back to the front and round to the other side.
            ch.set_walking(False,ch.direction);self.chase_turn_dir=None
            ch.play('turnback',lambda:self.chase_step() if self.chasing else None)
            return
        if not ch.walking:
            if self.chase_turn_dir!=direction:
                # Turn round first: the 3D turn from facing you to running sideways.
                self.chase_turn_dir=direction
                ch.set_walking(False,direction)
                ch.play('turn',lambda:self.chase_step() if self.chasing else None)
                return
            ch.set_walking(True,direction,run=True)
        speed=size*3.2/math.sqrt(ch.walk_speed())
        nx=round(x+direction*min(abs(dx),max(1,speed*dt)))
        self.root.geometry(f'+{nx}+{self.walk_y}')
        ch.advance(nx-x)
        self.motion_timer=self.root.after(16,self.chase_step)

    def leap(self):
        """Jump up towards the pointer with both arms, hands closing at the top."""
        ch=self.character;size=ch.size
        self.chase_turn_dir=None
        self.chase_tries+=1
        px,py=self.root.winfo_pointerxy()
        x0=self.root.winfo_x();y0=self.walk_y
        rise=max(size*.1,min(size*(self.reach+.45),y0-(py-size*.28)))
        rise=min(rise,max(size*.1,y0))                    # never above the top of the screen
        if rise>size*.3:
            ch.shadow=False;ch.frame_key=None            # off the ground: the shadow stays behind
        duration=ACTION_MS['catch']/1000
        started=time.monotonic();caught=[False]
        ch.play('catch')
        def fly():
            self.motion_timer=None
            if not self.chasing:return
            u=min(1,(time.monotonic()-started)/duration)
            h=rise*math.sin(math.pi*min(1,max(0,(u-.22)/.66)))
            y=round(y0-h)
            self.root.geometry(f'+{x0}+{y}')
            if not caught[0] and .3<=u<=.9:
                # Caught when the pointer is at the hands, or anywhere on the upper half of MOODI.
                qx,qy=self.root.winfo_pointerxy()
                if abs(qx-(x0+size/2))<size*.45 and y<=qy<=y+size*.62:caught[0]=True
            if u<1:
                self.motion_timer=self.root.after(16,fly);return
            self.root.geometry(f'+{x0}+{y0}')
            ch.shadow=True;ch.frame_key=None
            if caught[0]:self.end_chase(True)
            elif self.chase_tries>=3:self.end_chase(False)
            else:self.chase_step()
        fly()

    def end_chase(self,caught,quiet=False):
        """The game is over: a happy hug (caught), a shrug (missed), then back home."""
        if not self.chasing:return
        self.chasing=False
        if self.motion_timer:
            self.root.after_cancel(self.motion_timer);self.motion_timer=None
        ch=self.character
        ch.set_walking(False,ch.direction)
        ch.shadow=True;ch.frame_key=None
        self.walk_y=self.ground_y()
        self.root.geometry(f'+{self.root.winfo_x()}+{self.walk_y}')
        self.last_game=time.monotonic()
        if quiet:
            self.go_home_after=True                      # once the pop-up (or reminder) is done
            ch.draw();return
        if caught:
            self.send_hearts(5)
            self.gesture('caught',self.walk_home)
        else:
            self.gesture('miss',self.walk_home)

    def walk_home(self):
        """Back to where MOODI was before the game."""
        home=self.chase_home
        if home is None or self.app.closed or self.state!='present':return
        if abs(self.root.winfo_x()-home)<4:
            self.chase_home=None;return
        def arrived():
            self.chase_home=None
            self.gesture('turnback',lambda:None)
        self.character.set_walking(False,-1 if home<self.root.winfo_x() else 1)
        self.gesture('turn',lambda:self.walk_to(home,arrived))

    def kiss_tick(self):
        """Every two hours, a flying kiss with hearts. It waits for a free moment: never in the
        middle of a pop-up, a rest or a walk."""
        now=time.monotonic()
        settings=self.app.settings
        if now<self.next_kiss or self.app.closed:return
        if not settings.get('flying_kisses',True) or settings.get('paused'):
            self.next_kiss=now+self.kiss_seconds;return
        character=self.character
        if self.state=='present' and self.stay:
            if (self.bubble is not None or self.visiting or character.walking or character.action is not None
                    or character.lying() or self.app.checkin is not None):
                return                                   # try again in a moment
            self.next_kiss=now+self.kiss_seconds
            self.run_acts(['kiss'])
            self.make_face('in_love',3)
        elif self.state=='away' and not self.hidden_timer:
            self.next_kiss=now+self.kiss_seconds
            if not any(m['kind']=='kiss' for m in self.mail):
                self.mail.append({'kind':'kiss','name':'','uid':None,'face':'in_love',
                                  'text':'Sending you a flying kiss!','second':random.choice(CHEERS)})
                self.deliver_mail()

    def restore(self):
        self.hidden_timer=None
        self.ask()

    # ---- friends: hi, hearts and requests from other MOODIs -------------------------
    def fill_friends_menu(self):
        """Right-click menu > Friends: one line to send to each friend, and the window."""
        menu=self.friends_menu
        menu.delete(0,'end')
        menu.add_command(label='Friends and my friend code…',command=self.app.open_friends)
        service=self.app.friends
        if not service or not service.enabled:return
        known=service.client.known_friends()
        if known:menu.add_separator()
        for friend in known[:12]:
            uid,name=friend['uid'],friend['name']
            menu.add_command(label=f'Say hi to {name}',command=lambda u=uid,n=name:self.app.send_to_friend(u,n,'hi'))
            menu.add_command(label=f'Send hearts to {name}',command=lambda u=uid,n=name:self.app.send_to_friend(u,n,'hearts'))

    def friend_message(self,name,kind,uid=None):
        self.mail.append({'kind':kind,'name':name,'uid':uid})
        self.deliver_mail()

    def friend_requests(self,requests):
        for request in requests:
            if not any(m['kind']=='request' and m['uid']==request['uid'] for m in self.mail):
                self.mail.append({'kind':'request','name':request['name'],'uid':request['uid']})
        self.deliver_mail()

    def note(self,text,second='',face='happy'):
        """A short message from MOODI itself (for example, that a hi could not be sent)."""
        self.mail.append({'kind':'note','name':'','uid':None,'text':text,'second':second,'face':face})
        self.deliver_mail()

    def mail_free(self):
        return (not self.app.closed and self.hidden_timer is None and self.app.checkin is None
                and self.bubble is None and not self.visiting and not self.character.walking and not self.chasing
                and (self.state=='away' or (self.state=='present' and self.stay)))

    def deliver_mail(self):
        if not self.mail or not self.mail_free():return
        item=self.mail.pop(0)
        name=item['name']
        if item['kind']=='hi':
            said=(f'{name} says hi!','A little wave from a friend, just for you.');act='wave';face='excited'
        elif item['kind']=='hearts':
            said=(f'{name} sent you hearts.','Someone is thinking of you right now.');act='love';face='in_love'
        elif item['kind'] in ('deadlines','soon','behind','reminder','check','late'):
            said=(item['head'],item['lines']);act='wave';face=item.get('face','determined')
        elif item['kind']=='update':
            said=(f'A new MOODI is ready: version {item["version"]}.',
                  (item.get('notes') or 'It brings the newest changes.')+' Your journal stays just as it is.')
            act='wave';face='amazed'
        elif item['kind']=='request':
            said=(f'{name} wants to be friends with your MOODI.',
                  'Friends can send each other a hi or hearts. Nothing from your journal is shared.')
            act='wave';face='hopeful'
        elif item['kind']=='kiss':
            said=(item['text'],item.get('second',''));act='kiss';face='in_love'
        else:
            said=(item['text'],item.get('second',''));act='wave';face=item.get('face') or 'happy'
        self.visit(said=said,act=act,reply=item if item['kind'] not in ('note','kiss') else None,face=face)

    def waits_for_answer(self):
        """Friend requests and updates stay up until answered; other words close by themselves."""
        return bool(self.reply and self.reply.get('kind') in ('request','update','deadlines','soon','behind',
                                                                'reminder','check','late'))

    def remind_deadlines(self,tasks,afternoon=False):
        """Tell the user what is due: in the first visit of the day, and again on the due day."""
        if not tasks:return
        today=datetime.now().astimezone().date()
        late=[t for t in tasks if assistant.is_overdue(t['due'])]
        if afternoon:
            head='Today is the day for '+('this:' if len(tasks)==1 else f'these {len(tasks)} things:')
        elif len(tasks)==1:
            head='One deadline is coming up.' if not late else 'One task is past its deadline.'
        else:
            head=f'{len(tasks)} deadlines are coming up.' if not late else f'{len(tasks)} deadlines, {len(late)} already past.'
        lines='\n'.join(f"• {t['text']}: {assistant.describe_due(t['due'],today)}" for t in tasks[:6])
        if len(tasks)>6:lines+=f'\n…and {len(tasks)-6} more on your list.'
        self.mail=[m for m in self.mail if m['kind']!='deadlines']
        self.mail.append({'kind':'deadlines','name':'','uid':None,'head':head,'lines':lines,
                          'face':'worried' if late else 'determined'})
        self.deliver_mail()

    def open_list_from_reminder(self):
        self.dismiss();self.app.open_todos()

    # ---- an hour before a deadline with a time ---------------------------------------------
    def remind_soon(self,task,now=None):
        """Walk up before a deadline: 'Send the report: due at 12:00 pm, in about 1 hour. How is it going?'"""
        now=(now or datetime.now().astimezone()).replace(tzinfo=None)
        due=assistant.due_datetime(task['due'])
        minutes=max(1,round((due-now).total_seconds()/60))
        left=(f'{minutes} minutes' if minutes<55 else 'about 1 hour' if minutes<=65 else
              f'about {round(minutes/60)} hours')
        head=random.choice(SOON_HEADS)
        lines=(f"This is a friendly reminder that \"{task['text']}\" is due at {assistant.fmt_clock(due.time())}, "
               f"in {left}. {random.choice(CHEERS)} How is it going?")
        self.mail=[m for m in self.mail if not (m['kind']=='soon' and m.get('todo_id')==task['id'])]
        self.urgent({'kind':'soon','name':'','uid':None,'todo_id':task['id'],'text':task['text'],'head':head,
                     'lines':lines,'face':'hopeful'})

    URGENT=('soon','reminder','check','late')

    def urgent(self,item):
        """A reminder at a set time: before other news (after earlier reminders), and MOODI makes room for it."""
        place=next((i for i,m in enumerate(self.mail) if m['kind'] not in self.URGENT),len(self.mail))
        self.mail.insert(place,item)
        if self.chasing:self.end_chase(False,quiet=True)   # a game of catch can wait
        if self.hidden_timer:
            # "Walk away for 10 minutes" waits for nothing that has a time.
            self.root.after_cancel(self.hidden_timer);self.hidden_timer=None
        if (self.bubble is not None and not self.bubble_typing and self.app.checkin is None
                and not (self.reply and self.reply.get('kind') in self.URGENT+('request','update'))):
            # A check-in nobody is typing in comes back later; other news waits its turn again.
            earlier=self.reply if self.bubble_mode=='words' else None
            self.dismiss()
            if earlier:self.mail.append(earlier)
        self.deliver_mail()

    # ---- reminders the user asked for ----------------------------------------------------
    def remind_now(self,reminder,task=None,now=None):
        """'Reminder: Deadline at 10:00 pm' or, at the deadline, 'It is 10:00 pm. Did you submit it?'"""
        now=(now or datetime.now().astimezone()).replace(tzinfo=None)
        text=task['text'] if task else reminder['text']
        if reminder['kind']=='check':
            submit=bool(re.search(r'submit',reminder['text']+' '+text,flags=re.I))
            head=f"Hey there, it's {assistant.fmt_clock(now.time())}! " + ('Did you submit it?' if submit else 'Is it done?')
            item={'kind':'check','name':'','uid':None,'todo_id':reminder.get('todo_id'),'text':text,'head':head,
                  'lines':f"I promised to check on \"{text}\". Whatever the answer, I'm proud of you for working on it.",
                  'face':'hopeful','submit':submit}
        else:
            lines=''
            if task and task.get('due') and not task['done']:
                due=assistant.due_datetime(task['due'])
                minutes=round((due-now).total_seconds()/60)
                if assistant.parse_due(task['due'])[1] is None:
                    lines=f"This is a friendly reminder that \"{text}\" is due {assistant.describe_due(task['due'])}."
                elif minutes>0:
                    hours,mins=divmod(minutes,60)
                    left=' and '.join(b for b in ((f'{hours} hour'+('s' if hours!=1 else '')) if hours else '',
                                                  (f'{mins} minute'+('s' if mins!=1 else '')) if mins else '') if b)
                    lines=f"This is a friendly reminder that \"{text}\" is due at {assistant.fmt_clock(due.time())}, in {left}."
                else:
                    lines=f"Just a friendly reminder about \"{text}\". It was due at {assistant.fmt_clock(due.time())}."
                lines+=' '+random.choice(CHEERS)
            elif text=='Your reminder':
                lines="You asked me to remind you about now, so here I am!"
            else:
                lines=f"You asked me to remind you: {text[:1].lower()+text[1:]}. Here I am!"
            item={'kind':'reminder','name':'','uid':None,'todo_id':reminder.get('todo_id'),'text':text,
                  'head':random.choice(SOON_HEADS) if task and task.get('due') else 'Hey there! Friendly reminder time.',
                  'lines':lines,'face':'hopeful','task':bool(task and not task['done'])}
        self.urgent(item)

    def reminder_answer(self,answer):
        reply=self.reply or {}
        todo_id=reply.get('todo_id')
        self.dismiss()
        store=self.app.store
        try:
            if answer=='again':
                store.add_reminder(reply.get('text','Your reminder'),datetime.now().astimezone()+timedelta(minutes=10),
                                   'remind',todo_id)
                self.app.message.set('I will remind you again in 10 minutes.')
            elif answer=='done' and todo_id is not None:
                store.set_todo_done(todo_id);store.set_todo_status(todo_id,None)
                self.app.todos_changed(ticked=True)
                self.note(*DONE_WORDS,face='proud')
            elif answer=='not yet' and todo_id is not None:
                store.set_todo_status(todo_id,'not done yet')
                store.add_reminder(('Submit: ' if reply.get('submit') else '')+reply.get('text','Your task'),
                                   datetime.now().astimezone()+timedelta(minutes=15),'check',todo_id)
                self.app.todos_changed()
                self.mail.append({'kind':'late','name':'','uid':None,'todo_id':todo_id,'face':'determined',
                                  'head':"That's okay, no stress. You can still do it!",
                                  'lines':"Give it your best now. I'll check on you again in 15 minutes. "
                                          'If you need more time, you can move the deadline.'})
                self.deliver_mail()
        except (ValueError,sqlite3.Error,OSError) as error:
            self.app.message.set(str(error))

    def soon_answer(self,answer):
        """The answer to "How is it going?": done, on track, or running behind."""
        reply=self.reply or {}
        todo_id=reply.get('todo_id')
        self.dismiss()
        if todo_id is None:return
        try:
            if answer=='done':
                self.app.store.set_todo_done(todo_id)
                self.app.store.set_todo_status(todo_id,None)
            else:
                self.app.store.set_todo_status(todo_id,'on track' if answer=='on track' else 'running behind')
        except (ValueError,sqlite3.Error,OSError):
            return
        self.app.todos_changed(ticked=answer=='done')
        if answer=='done':
            self.note(*DONE_WORDS,face='proud')
        elif answer=='on track':
            self.note('Great, keep going!',"I'm cheering for you. You've got this.",face='determined')
        else:
            self.mail.append({'kind':'behind','name':'','uid':None,'todo_id':todo_id,'face':'hopeful',
                              'head':"That's okay, no stress. Take a deep breath.",
                              'lines':'One small step at a time, you can do it. If you need more time, you can move the deadline.'})
            self.deliver_mail()

    def move_deadline(self):
        reply=self.reply or {}
        self.dismiss()
        self.app.edit_todo(reply.get('todo_id'))

    def offer_update(self,info):
        self.mail=[m for m in self.mail if m['kind']!='update']
        if self.bubble_mode=='words' and self.reply and self.reply.get('kind')=='update':return
        self.mail.insert(0,{'kind':'update','name':'','uid':None,'version':info['version'],'notes':info.get('notes','')})
        self.deliver_mail()

    def accept_update(self):
        self.dismiss()
        self.app.update_now()

    def later_update(self):
        reply=self.reply
        self.dismiss()
        if reply:self.app.update_later(reply.get('version'))

    def answer_friend(self):
        reply=self.reply
        self.dismiss()
        if reply and reply.get('uid'):
            self.app.send_to_friend(reply['uid'],reply['name'],reply['kind'])

    def accept_friend(self):
        reply=self.reply
        self.dismiss()
        if reply and reply.get('uid'):
            self.app.accept_friend(reply['uid'],reply['name'])

    def sent_to_friend(self,kind):
        """A small show when a hi or hearts goes out."""
        if self.state=='present' and not self.character.walking and self.walk_duration_ms:
            if kind=='hearts':
                self.character.play('love');self.heart_timer=self.root.after(int(ACTION_MS['love']*.34),lambda:self.send_hearts(4))
                self.make_face('in_love',2.5)
            else:
                self.character.play('wave',duration_ms=900)
                self.make_face('happy',2.5)

    def reposition_bubble(self):
        if self.minimized and self.chip is not None:
            self.chip.show(*self.chip_position())
        if not self.bubble or not self.bubble.winfo_exists() or self.minimized:return
        self.bubble.update_idletasks()
        width=self.bubble.winfo_reqwidth();height=self.bubble.winfo_reqheight()
        x=max(8,min(self.root.winfo_x(),self.root.winfo_screenwidth()-width-8))
        y=self.root.winfo_y()-height+round(self.root.winfo_height()*.18)
        if y<8:y=min(self.root.winfo_y()+self.root.winfo_height()-12,self.root.winfo_screenheight()-height-8)
        self.bubble.geometry(f'+{x}+{max(8,y)}')

    def _show_bubble(self,kind='checkin'):
        from .app import BG, CARD, INK, MUTED, FONT, button, label, pixels
        compact = sys.platform == 'win32' and kind == 'checkin'
        if self.app.closed:return
        if kind=='checkin' and self.app.checkin:
            self.app.open_checkin()
            return
        if self.hidden_timer:self.root.after_cancel(self.hidden_timer);self.hidden_timer=None
        self.root.deiconify();self.root.lift()
        if self.bubble_mode==kind and self.bubble and self.bubble.winfo_exists():
            self.bubble.deiconify();self.reposition_bubble();return
        self.destroy_bubble()
        self.bubble_mode=kind
        self.chosen.set('');self.pressure.set('');self.intensity.set('3');self.status.set('')
        bubble=self.bubble=tk.Toplevel(self.root)
        bubble.withdraw();bubble.overrideredirect(True)
        bubble.configure(bg='#cab9dc')
        bubble.attributes('-topmost',True)
        frame=tk.Frame(bubble,bg=CARD,padx=8 if compact else 14,pady=6 if compact else 12)
        frame.pack(padx=1,pady=1,fill='both',expand=True)
        header=tk.Frame(frame,bg=CARD);header.pack(fill='x')
        label(header,'MOODI',size=9,bold=True,muted=True).pack(side='left')
        tk.Button(header,text='×',command=self.dismiss,bg=CARD,fg=MUTED,relief='flat',bd=0,font=(FONT,13),cursor='hand2').pack(side='right')
        self.minimize_button=tk.Button(header,text='–',command=self.minimize,bg=CARD,fg=MUTED,relief='flat',bd=0,
                                       font=(FONT,13,'bold'),cursor='hand2')
        self.minimize_button.pack(side='right',padx=(0,2))
        if compact:
            tk.Button(header,text='Snooze 10 min',command=self.snooze,bg=CARD,fg=MUTED,
                      relief='flat',bd=0,font=(FONT,9),cursor='hand2').pack(side='right',padx=8)
        if kind=='checkin':
            # Two columns: the check-in on the left, the to-do list on the right.
            from .app import TodoList
            columns=tk.Frame(frame,bg=CARD);columns.pack(fill='both',expand=True)
            frame=tk.Frame(columns,bg=CARD);frame.pack(side='left',anchor='n')
            tk.Frame(columns,bg='#e6dcef',width=1).pack(side='left',fill='y',padx=6 if compact else 12)
            room=max(pixels(self.root,170),min(pixels(self.root,400),self.root.winfo_screenheight()-pixels(self.root,330)))
            if compact:
                room=min(room,pixels(self.root,160))
            self.todo_panel=TodoList(columns,self.app,full=False,max_height=room,width=145 if compact else 230,
                                     on_type=self.type_in_bubble,on_layout=self.reposition_bubble)
            if compact:
                # Let the task viewport set the column width instead of the entry's default 20 characters.
                self.todo_panel.entry.configure(width=1)
            self.todo_panel.pack(side='left',anchor='n',fill='y')
        texts={'checkin':'A tiny pause? How are you feeling right now?',
               'summary':'Your day has a story. Want to see how it went?',
               'thanks':'Saved your moment. One small check-in, a little more kindness.',
               'noted':'Got it, your update is saved with this moment. Thank you for telling me.',
               'words':self.said[0]}
        wrap = 215 if compact else 285
        prompt = 'How are you feeling?' if compact else texts[kind]
        label(frame,prompt,size=11,bold=True,wraplength=wrap,justify='left').pack(anchor='w',pady=(4,5 if compact else 12))
        if kind=='noted' and self.filed:
            label(frame,self.filed,size=10,wraplength=wrap,justify='left').pack(anchor='w',pady=(0,10))
        if kind=='checkin':
            choices=tk.Frame(frame,bg=CARD);choices.pack(fill='x')
            self.mood_buttons={}
            for i,(key,(feeling,name,color)) in enumerate(MOODS.items()):
                control=tk.Button(choices,text=feeling,command=lambda key=key:self.choose(key),bg='#f4eff9',fg=INK,
                                  activebackground=color,relief='flat',font=(FONT,9),padx=3 if compact else 5,
                                  pady=2 if compact else 7,cursor='hand2')
                control.grid(row=i//3,column=i%3,sticky='nsew',padx=2,pady=1 if compact else 2)
                self.mood_buttons[key]=control
            for col in range(3):choices.columnconfigure(col,weight=1,uniform='mood')
            scores=tk.Frame(frame,bg=CARD);scores.pack(fill='x',pady=(5,4) if compact else (10,8))
            for text,var,values in [('Intensity 1–5',self.intensity,['1','2','3','4','5']),
                                    ('Pressure 0–5',self.pressure,['0','1','2','3','4','5'])]:
                group=tk.Frame(scores,bg=CARD);group.pack(side='left',fill='x',expand=True,padx=3)
                label(group,text,size=9).pack(anchor='w')
                ttk.Combobox(group,textvariable=var,values=values,state='readonly',width=6).pack(fill='x',pady=(4,0))
            label(frame,'Quick update (optional)',size=9).pack(anchor='w',padx=3)
            box=self.update_box=tk.Text(frame,height=2 if compact else 3,width=20 if compact else 30,
                                        wrap='word',font=(FONT,10),bg='#f8f5fc',fg=INK,
                                        insertbackground=INK,relief='flat',padx=8,pady=3 if compact else 6,undo=True,
                                        highlightthickness=1,highlightbackground='#d9cde8',highlightcolor='#796098')
            box.pack(fill='x',padx=3,pady=(4,2))
            if self.draft:box.insert('1.0',self.draft)
            # The bubble never takes the keyboard by itself; it does when you click in the box.
            box.bind('<Button-1>',lambda _:self.root.after(1,self.type_in_bubble),add='+')
            box.bind('<Return>',lambda _:(self.save(),'break')[1])
            box.bind('<Shift-Return>',lambda _:None)
            box.bind('<Escape>',lambda _:(self.character.focus_set(),'break')[1])
            label(frame,'Enter saves · Shift+Enter for a new line',muted=True,size=8).pack(anchor='w',padx=3,pady=(0,6))
            label(frame,textvariable=self.status,muted=True,size=9,wraplength=wrap,justify='left').pack(anchor='w')
            row=tk.Frame(frame,bg=CARD);row.pack(fill='x',pady=(6,0))
            save_button=button(row,'Save moment',self.save,primary=True)
            more_button=button(row,'Add more…',self.add_more)
            if compact:
                save_button.configure(pady=4)
                more_button.configure(pady=4)
            save_button.pack(side='left',fill='x',expand=True,padx=(0,4))
            more_button.pack(side='right',fill='x',expand=True)
            if not compact:
                tk.Button(frame,text='Ask me in 10 minutes',command=self.snooze,bg=CARD,fg=MUTED,relief='flat',font=(FONT,9),cursor='hand2').pack(pady=(7,0))
        elif kind=='words':
            if self.said[1]:
                label(frame,self.said[1],size=10,wraplength=285,justify='left').pack(anchor='w',pady=(0,12))
            reply=self.reply
            if reply and reply['kind']=='request':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Accept',self.accept_friend,primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Not now',self.dismiss).pack(side='right',padx=(6,0))
            elif reply and reply['kind']=='soon':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Done!',lambda:self.soon_answer('done'),primary=True).pack(side='left',fill='x',expand=True)
                button(row,'On track',lambda:self.soon_answer('on track')).pack(side='left',padx=(6,0))
                button(row,'Running behind',lambda:self.soon_answer('behind')).pack(side='left',padx=(6,0))
            elif reply and reply['kind']=='reminder':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                if reply.get('task'):
                    button(row,'Done!',lambda:self.reminder_answer('done'),primary=True).pack(side='left',fill='x',expand=True)
                    button(row,'Thanks',self.dismiss).pack(side='left',padx=(6,0))
                else:
                    button(row,'Thanks, MOODI',self.dismiss,primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Again in 10 min',lambda:self.reminder_answer('again')).pack(side='left',padx=(6,0))
            elif reply and reply['kind']=='check':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Yes, submitted!' if reply.get('submit') else 'Yes, done!',lambda:self.reminder_answer('done'),
                       primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Not yet',lambda:self.reminder_answer('not yet')).pack(side='left',padx=(6,0))
            elif reply and reply['kind']=='late':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Okay',self.dismiss,primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Move the deadline',self.move_deadline).pack(side='left',padx=(6,0))
            elif reply and reply['kind']=='behind':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Move the deadline',self.move_deadline,primary=True).pack(side='left',fill='x',expand=True)
                button(row,"I'll manage",self.dismiss).pack(side='right',padx=(6,0))
            elif reply and reply['kind']=='deadlines':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Open my to-do list',self.open_list_from_reminder,primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Got it',self.dismiss).pack(side='right',padx=(6,0))
            elif reply and reply['kind']=='update':
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Update now',self.accept_update,primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Later',self.later_update).pack(side='right',padx=(6,0))
            elif reply and reply['kind'] in ('hi','hearts'):
                row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
                button(row,'Wave back' if reply['kind']=='hi' else 'Send hearts back',self.answer_friend,
                       primary=True).pack(side='left',fill='x',expand=True)
                button(row,'Thank you',self.dismiss).pack(side='right',padx=(6,0))
            else:
                button(frame,'Thank you, MOODI',self.dismiss,primary=True).pack(fill='x')
        else:
            row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
            button(row,'See my day',self.see_day,primary=True).pack(side='left',fill='x',expand=True)
            button(row,'Later' if kind=='summary' else 'All done',self.dismiss).pack(side='right',padx=(6,0))
            if kind=='summary' and self.week_ends_today():
                # Sunday: the week is complete, so offer the weekly report with the day's summary.
                label(frame,'It is Sunday. Your weekly report is ready too.',size=9,wraplength=285,justify='left').pack(anchor='w',pady=(10,4))
                button(frame,'See my week',self.see_week).pack(fill='x')
        if kind!='words' and not compact:
            label(frame,'Click character to chat · Drag to move · Right-click for menu',muted=True,size=8,wraplength=wrap,justify='left').pack(anchor='w',pady=(10,0))
        # Do not grab focus or lock input in the user's working application.
        bubble.update_idletasks();self.reposition_bubble();bubble.deiconify();bubble.lift()
        self.root.after_idle(self.shape.apply)

    def choose(self,mood):
        self.chosen.set(mood);self.set_mood(mood)
        self.make_face(MOOD_FACE.get(mood),3.5)
        for key,control in self.mood_buttons.items():
            control.configure(bg=MOODS[key][2] if key==mood else '#f4eff9')
        self.status.set(f'{MOODS[mood][1]} is here. Choose your pressure, then save.')

    def save(self):
        command=friends.parse_command(self.quick_update())
        if command:
            # "send hi to Maya" in the quick update box is a message for a friend, not a note.
            kind,name=command
            self.draft=''
            if self.update_box and self.update_box.winfo_exists():self.update_box.delete('1.0','end')
            self.status.set(f'Sending {"hi" if kind=="hi" else "hearts"} to {name}…')
            self.app.send_to_friend_named(kind,name,self.status.set)
            return
        text=self.quick_update()
        if assistant.is_reminder_request(text):
            # "Remind me in 5 minutes and make sure I submitted at the deadline": set, nothing else saved.
            message=self.app.set_reminder(text)
            if message.startswith('Okay') or message.startswith('I put'):
                self.draft=''
                if self.update_box and self.update_box.winfo_exists():self.update_box.delete('1.0','end')
                self.make_face('happy',3)
            else:
                self.make_face('confused',3)
            self.status.set(message)
            return
        if assistant.is_question(text):
            # "Did I tell you about the proposal?": an answer from the journal, nothing is saved.
            self.make_face('thinking',1.2)
            try:result=assistant.answer(self.app.store,text)
            except (sqlite3.Error,OSError) as error:
                self.status.set(str(error));return
            shown=assistant.answer_text(result,limit=3)
            if len(result['lines'])>3:shown+=f"\n…and {len(result['lines'])-3} more. Right-click me, Ask MOODI, to see them all."
            self.status.set(shown)
            self.root.after(1200,lambda:self.make_face('happy' if result['found'] else 'confused',3))
            self.draft=''
            if self.update_box and self.update_box.winfo_exists():self.update_box.delete('1.0','end')
            self.app.remember_question(text,result)
            return
        if not self.chosen.get():self.status.set('Choose a feeling first.');return
        if not self.pressure.get():self.status.set('Choose your pressure from 0 (none) to 5 (very high).');return
        # Sort the words into the journal: to-dos (with deadlines), progress, ideas and the note.
        parts=assistant.sort_update(text)
        try:
            self.app.store.add(mood=self.chosen.get(),intensity=int(self.intensity.get()),pressure=int(self.pressure.get()),
                               topic=parts['topic'][:160],note=parts['note'],idea=parts['idea'],progress=parts['progress'],quick=True)
            for task,due in parts['tasks']:
                self.app.store.add_todo(task[:200],due=due)
        except (ValueError,sqlite3.Error,OSError) as error:
            self.status.set(str(error));return
        self.filed=assistant.sorted_summary(parts) if (parts['tasks'] or parts['idea'] or parts['progress'] or parts['topic']) else ''
        note=text
        self.draft=''
        if self.update_box and self.update_box.winfo_exists():self.update_box.delete('1.0','end')
        if parts['tasks']:self.app.todos_changed()
        self.app.schedule.reset();self.app.refresh();self.ask('noted' if note else 'thanks')
        self.make_face('happy',3)
        self.plan_visit()                              # kind words follow 20 minutes after this check-in
        # A thank-you: hands to the heart and a few hearts, then off it goes.
        if self.walk_duration_ms:
            self.character.play('love',duration_ms=self.acknowledgement_ms)
            self.heart_timer=self.root.after(int(self.acknowledgement_ms*.34),lambda:self.send_hearts(4))
        self.depart_timer=self.root.after(self.acknowledgement_ms+(3500 if self.filed else 0),self.step_back)

    def add_more(self):
        mood=self.chosen.get();intensity=self.intensity.get();pressure=self.pressure.get()
        note=self.quick_update()
        self.destroy_bubble()
        self.app.open_checkin()
        if self.app.checkin:
            if note and not self.app.checkin.fields['note'].get('1.0','end').strip():
                self.app.checkin.fields['note'].insert('1.0',note)
            self.draft=''
            if mood:
                self.app.checkin.mood.set(mood);self.app.checkin.change_mood()
            if intensity:self.app.checkin.intensity.set(int(intensity))
            if pressure:self.app.checkin.pressure.set(int(pressure))

    def week_ends_today(self):
        from datetime import date
        return date.today().weekday()==6

    def see_week(self):
        self.step_back();self.app.open_weekly()

    def see_day(self):
        self.step_back();self.app.open_journal()
