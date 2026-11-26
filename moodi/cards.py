"""Local PNG card renderer. No private journal text is read by this module."""
from collections import Counter
from datetime import date, datetime
from pathlib import Path
import os
from .core import MOODS


def card_data(day, entries):
    # An explicit allowlist: project names and free-text notes never enter the renderer.
    counts=Counter(e['mood'] for e in entries)
    return {'day':day,'total':len(entries),'moods':dict(counts),
            'ideas':sum(bool(e['idea']) for e in entries),
            'progress':sum(bool(e['progress']) for e in entries),
            'pressure':[{'time':datetime.fromisoformat(e['timestamp']).strftime('%H:%M'),
                         'value':e['pressure']} for e in entries[-8:]]}


def default_caption(data):
    if not data['total']:
        return 'A blank page is still part of the story.'
    if len(data['moods'])>=3:
        return 'My feelings held a team meeting. Everyone had opinions.'
    if any(p['value']>=4 for p in data['pressure']):
        return 'A few plot twists. One tiny main character. Still here.'
    return 'A little work, a few feelings, and one very important snack break.'


def font(size,bold=False):
    from PIL import ImageFont
    windows=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    candidates=[windows/('segoeuib.ttf' if bold else 'segoeui.ttf'),
                Path('/usr/share/fonts/truetype/dejavu')/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),
                Path('/Library/Fonts')/('Arial Bold.ttf' if bold else 'Arial.ttf')]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path),size)
    return ImageFont.load_default(size=size)


def wrap(draw,text,fnt,width,max_lines=None):
    lines=[]
    current=''
    for word in ' '.join(text.split()).split(' '):
        trial=(current+' '+word).strip()
        if draw.textlength(trial,font=fnt)<=width:
            current=trial
        else:
            if current:lines.append(current)
            current=''
            # Long unbroken words are split rather than clipped.
            for char in word:
                if draw.textlength(current+char,font=fnt)>width and current:
                    lines.append(current);current=''
                current+=char
    if current:lines.append(current)
    if max_lines and len(lines)>max_lines:
        lines=lines[:max_lines]
        while lines[-1] and draw.textlength(lines[-1]+'…',font=fnt)>width:
            lines[-1]=lines[-1][:-1]
        lines[-1]+='…'
    return lines


def mascot(draw,xy,size,color,expression='happy'):
    x,y=xy;s=size/200
    def box(a,b,c,d):return (x+a*s,y+b*s,x+c*s,y+d*s)
    draw.ellipse(box(15,172,185,193),fill='#ded3ed')
    draw.ellipse(box(34,24,168,170),fill=color)
    draw.ellipse(box(14,106,56,141),fill=color)
    draw.ellipse(box(148,100,187,136),fill=color)
    draw.ellipse(box(49,153,86,181),fill=color)
    draw.ellipse(box(114,153,151,181),fill=color)
    draw.polygon([(x+a*s,y+b*s) for a,b in [(68,33),(88,6),(108,32),(128,14),(144,44)]],fill=color)
    for a in (71,124):
        if expression=='sleepy':
            draw.arc(box(a-3,78,a+15,94),20,160,fill='#42354f',width=max(2,round(3*s)))
        else:
            draw.ellipse(box(a,77,a+12,94),fill='#42354f')
            draw.ellipse(box(a+2,78,a+5,82),fill='white')
    draw.ellipse(box(51,100,72,111),fill='#e9a6a9')
    draw.ellipse(box(134,100,155,111),fill='#e9a6a9')
    if expression=='sleepy':
        draw.ellipse(box(96,115,110,131),fill='#72506e')
    elif expression=='surprised':
        draw.ellipse(box(94,113,111,132),fill='#72506e')
    elif expression=='sad':
        draw.arc(box(81,117,123,149),190,350,fill='#594365',width=max(2,round(3*s)))
    else:
        draw.arc(box(82,103,123,133),0,180,fill='#594365',width=max(2,round(3*s)))
    # Tiny floating sparkles.
    for a,b in [(15,45),(181,44),(194,151)]:
        draw.line((x+(a-5)*s,y+b*s,x+(a+5)*s,y+b*s),fill='#ac91c7',width=max(2,round(2*s)))
        draw.line((x+a*s,y+(b-5)*s,x+a*s,y+(b+5)*s),fill='#ac91c7',width=max(2,round(2*s)))


def render_card(data,caption=None,show_pressure=True,story=False):
    from PIL import Image, ImageDraw
    image=Image.new('RGB',(1080,1350),'#f5f0fb')
    draw=ImageDraw.Draw(image)
    ink='#352b49';muted='#81728f';purple='#795e9c'
    def text(x,y,value,size=26,bold=False,fill=ink):
        draw.text((x,y),str(value),font=font(size,bold),fill=fill)
    def panel(box):draw.rounded_rectangle(box,radius=28,fill='#ffffff')
    draw.ellipse((820,-160,1240,240),fill='#e9ddf5')
    draw.ellipse((-120,1120,220,1500),fill='#e8e0f3')
    text(64,48,'M O O D I',30,True,purple)
    date_label=date.fromisoformat(data['day']).strftime('%A, %d %B %Y')
    text(64,96,('DEMO DATA · ' if data.get('demo') else '')+date_label,23,False,muted)
    text(64,160,'My day had',60,True)
    text(64,231,'a whole cast.',60,True)
    dominant=max(data['moods'],key=data['moods'].get) if data['moods'] else 'calm'
    expression='sad' if dominant in ('sadness','demotivated','unproductive') else 'surprised' if dominant in ('anxiety','fear') else 'sleepy' if dominant=='sleepy' else 'happy'
    mascot(draw,(780,130),210,MOODS[dominant][2],expression)
    caption=default_caption(data) if caption is None else caption
    caption=' '.join(caption.split())[:180]
    for i,line in enumerate(wrap(draw,caption,font(27),900,3)):
        text(64,350+i*36,line,27)
    panel((56,468,1024,576))
    for x,value,name in [(90,data['total'],'CHECK-INS'),(405,data['ideas'],'IDEA ENTRIES'),(720,data['progress'],'PROGRESS NOTES')]:
        text(x,480,value,36,True,purple);text(x,532,name,17,True,muted)
    panel((56,600,1024,996))
    text(84,624,'THE MOOD MIX',24,True)
    text(84,661,'Number of check-ins · not hours spent in each feeling',18,False,muted)
    max_count=max(data['moods'].values(),default=1)
    # Room for eight rows: the feelings that were recorded (the most frequent eight if there are more).
    recorded=[key for key in MOODS if data['moods'].get(key)]
    if len(recorded)>8:
        keep=set(sorted(recorded,key=lambda key:-data['moods'][key])[:8]);recorded=[key for key in recorded if key in keep]
    for i,key in enumerate(recorded or list(MOODS)[:8]):
        feeling,name,color=MOODS[key]
        y=704+i*34;count=data['moods'].get(key,0)
        text(84,y-2,feeling,20)
        draw.rounded_rectangle((308,y+2,920,y+23),radius=10,fill='#f2edf8')
        if count:
            draw.rounded_rectangle((308,y+2,308+max(12,612*count/max_count),y+23),radius=10,fill=color)
        text(954,y-3,count,21,True)
    panel((56,1020,1024,1248))
    if show_pressure:
        text(84,1042,'PRESSURE CHECK',24,True)
        text(84,1080,f'Latest {len(data["pressure"])} check-ins · self-rated 0 none / 5 high',18,False,muted)
        bars=data['pressure']
        if not bars:
            text(84,1146,'No pressure ratings recorded yet.',23,False,muted)
        width=850/max(len(bars),1)
        for i,p in enumerate(bars):
            x=90+i*width;h=max(4,p['value']/5*64)
            draw.rounded_rectangle((x,1197-h,x+min(65,width-15),1197),radius=7,fill='#b49acf')
            text(x,1197-h-24,p['value'],17,True,purple)
            text(x,1205,p['time'],16,False,muted)
    else:
        text(84,1042,'TODAY’S TINY COMIC',24,True)
        for x,feeling,copy in [(145,'calm','Checked in.'),(440,'anxiety','Felt things.'),(735,'joy','Still here.')]:
            mascot(draw,(x,1080),110,MOODS[feeling][2],'surprised' if feeling=='anxiety' else 'happy')
            text(x-10,1205,copy,20,True,purple)
    text(64,1280,'A few snapshots. A human day. Made with MOODI.',21,False,muted)
    if story:
        tall=Image.new('RGB',(1080,1920),'#f5f0fb')
        tall.paste(image,(0,285))
        d=ImageDraw.Draw(tall)
        d.text((64,123),'TODAY, IN FEELINGS',font=font(32,True),fill=purple)
        d.text((64,1720),'My little daily check-in.',font=font(32,True),fill=purple)
        return tall
    return image
