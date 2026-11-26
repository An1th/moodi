"""'My day in pictures': the day's check-ins drawn as a small comic.

Each panel is one part of the day. It shows the MOODI character for the main
feeling in that part, the time of day, a pressure meter and a short caption.
Captions come from the local AI reflection when there is one, otherwise from a
built-in line for the feeling. Rendered locally with Pillow; nothing is uploaded.
"""
from collections import Counter
from datetime import datetime
from .core import MOODS
from .cards import font, wrap

INK = '#352b49'
MUTED = '#81728f'
PURPLE = '#795e9c'
MAX_PANELS = 4

FALLBACK = {
    'joy': 'Good vibes only.',
    'sadness': 'A heavier moment.',
    'anxiety': 'So much at once.',
    'anger': 'Grr. Deep breath.',
    'fear': 'A little worried.',
    'disgust': 'Ugh. Enough of that.',
    'calm': 'Steady and okay.',
    'sleepy': 'Running on yawns.',
    'motivated': 'Let’s do this.',
    'demotivated': 'Not feeling it today.',
    'productive': 'Ticking things off.',
    'unproductive': 'Busy going nowhere.',
}

# A pose that tells the feeling at a glance (see characters.character_image).
POSES = {
    'joy': dict(h2=(36, -52), bob=-4, tilt=-3, mouth=1),
    'sadness': dict(droop=6, tilt=4, nod=6, h1=(4, 4), h2=(-4, 4)),
    'anxiety': dict(h1=(-14, -50), h2=(14, -50), sy=1.02),
    'anger': dict(tilt=6, sx=1.05, sy=0.95, h1=(-10, -8), h2=(10, -8)),
    'fear': dict(look=-1, tilt=-4, sy=0.95, h1=(18, -16), h2=(-18, -16)),
    'disgust': dict(tilt=5, look=1, nod=-4, h2=(-22, -14)),
    'calm': dict(bob=-2),
    'sleepy': dict(yawn=1, h1=(-14, -46), h2=(14, -46), zz=2, tilt=-2),
    'motivated': dict(h1=(-22, -58), h2=(22, -58), jump=6, mouth=1),
    'demotivated': dict(droop=7, tilt=5, nod=8, h1=(4, 5), h2=(-4, 5)),
    'productive': dict(h2=(30, -44), tilt=-2, bob=-2),
    'unproductive': dict(tilt=-4, nod=-5, h2=(14, -52), look=1),
}

TIMES = {  # name, background, accent
    'Morning': ('#fff3d6', '#f2b84b'),
    'Afternoon': ('#e2f0fb', '#7fb4e0'),
    'Evening': ('#efe4f8', '#9a82c4'),
}


def comic_groups(entries):
    """Split the day's check-ins (in time order) into up to four parts."""
    count = min(MAX_PANELS, len(entries))
    if not count:
        return []
    groups, start = [], 0
    for i in range(count):
        end = round((i + 1) * len(entries) / count)
        groups.append(entries[start:end])
        start = end
    return groups


def panel_info(group):
    times = [datetime.fromisoformat(e['timestamp']) for e in group]
    counts = Counter(e['mood'] for e in group)
    top = max(counts.values())
    mood = [e['mood'] for e in group if counts[e['mood']] == top][-1]   # ties: the latest
    middle = times[0] + (times[-1] - times[0]) / 2
    part = 'Morning' if middle.hour < 12 else 'Afternoon' if middle.hour < 17 else 'Evening'
    span = times[0].strftime('%H:%M') + ('' if times[-1] == times[0] else '–' + times[-1].strftime('%H:%M'))
    return {'mood': mood, 'part': part, 'time': span, 'pressure': max(e['pressure'] for e in group),
            'feelings': [MOODS[e['mood']][0] for e in group]}


def payload_panels(entries):
    """What the AI is told about each panel, so it can caption them in order."""
    return [{'panel': i + 1, 'time': info['time'], 'feelings': info['feelings']}
            for i, info in enumerate(panel_info(g) for g in comic_groups(entries))]


def captions_for(panels, report):
    found = (report or {}).get('result', {}).get('panel_captions') if report else None
    if isinstance(found, list) and len(found) == len(panels) and all(isinstance(c, str) and c.strip() for c in found):
        return [c.strip() for c in found]
    return [FALLBACK[p['mood']] for p in panels]


def _icon(draw, part, box, accent):
    x2, y1 = box[2] - 34, box[1] + 30
    if part == 'Morning':
        draw.ellipse((x2 - 44, y1, x2, y1 + 44), fill=accent)
        for k in range(8):
            import math
            a = k * math.pi / 4
            cx, cy = x2 - 22, y1 + 22
            draw.line((cx + 30 * math.cos(a), cy + 30 * math.sin(a), cx + 40 * math.cos(a), cy + 40 * math.sin(a)),
                      fill=accent, width=4)
    elif part == 'Afternoon':
        draw.ellipse((x2 - 40, y1 - 4, x2, y1 + 36), fill='#f6c75a')
        for dx, dy, r in ((-58, 22, 18), (-38, 14, 22), (-16, 24, 17)):
            draw.ellipse((x2 + dx - r, y1 + dy - r, x2 + dx + r, y1 + dy + r), fill='white')
    else:
        draw.ellipse((x2 - 44, y1, x2, y1 + 44), fill=accent)
        draw.ellipse((x2 - 30, y1 - 8, x2 + 8, y1 + 32), fill=TIMES['Evening'][0])
        for sx, sy in ((x2 - 80, y1 + 10), (x2 - 64, y1 + 44), (x2 - 104, y1 + 34)):
            draw.line((sx - 6, sy, sx + 6, sy), fill=accent, width=3)
            draw.line((sx, sy - 6, sx, sy + 6), fill=accent, width=3)


def _bubble(draw, box, text, tail_x):
    fnt = font(25, True)
    width = box[2] - box[0] - 48
    lines = wrap(draw, text, fnt, width, 3)
    height = 14 + 33 * len(lines)
    x1, y1 = box[0], box[1]
    x2, y2 = box[2], box[1] + height + 14
    draw.rounded_rectangle((x1, y1, x2, y2), radius=22, fill='white', outline='#d9cde8', width=2)
    draw.polygon([(tail_x - 14, y2 - 2), (tail_x + 14, y2 - 2), (tail_x, y2 + 22)], fill='white')
    draw.line((tail_x - 14, y2, tail_x, y2 + 22, tail_x + 14, y2), fill='#d9cde8', width=2)
    for i, line in enumerate(lines):
        draw.text((x1 + 22, y1 + 14 + 33 * i), line, font=fnt, fill=INK)
    return y2 + 22


def _panel(image, draw, box, info, caption, number):
    from .characters import character_image
    background, accent = TIMES[info['part']]
    draw.rounded_rectangle(box, radius=30, fill=background)
    x1, y1, x2, y2 = box
    draw.text((x1 + 26, y1 + 22), f'{number}. {info["part"]}', font=font(24, True), fill=PURPLE)
    draw.text((x1 + 26, y1 + 54), info['time'], font=font(21), fill=MUTED)
    _icon(draw, info['part'], box, accent)
    bottom = _bubble(draw, (x1 + 22, y1 + 92, x2 - 22), caption, (x1 + x2) // 2)
    meter_y = y2 - 44
    room = meter_y - bottom + 4
    size = max(80, min(room, x2 - x1 - 80, 340))
    character = character_image(info['mood'], size, **POSES[info['mood']])
    image.paste(character, ((x1 + x2 - size) // 2, meter_y - size + 6), character)
    draw.text((x1 + 26, meter_y + 2), 'Pressure', font=font(19), fill=MUTED)
    for k in range(5):
        cx = x1 + 128 + k * 24
        filled = k < info['pressure']
        draw.ellipse((cx, meter_y + 7, cx + 15, meter_y + 22), fill=accent if filled else 'white',
                     outline=accent, width=2)
    label = MOODS[info['mood']][0]
    w = draw.textlength(label, font=font(20, True))
    draw.rounded_rectangle((x2 - w - 50, meter_y - 2, x2 - 22, meter_y + 30), radius=15, fill=MOODS[info['mood']][2])
    draw.text((x2 - w - 36, meter_y + 2), label, font=font(20, True), fill=INK)


def render_comic(day, entries, report=None, story=False):
    """Draw the comic as a 1080 x 1350 (or 1080 x 1920 story) RGB image."""
    from PIL import Image, ImageDraw
    height = 1920 if story else 1350
    image = Image.new('RGB', (1080, height), '#f5f0fb')
    draw = ImageDraw.Draw(image)
    draw.ellipse((820, -170, 1240, 230), fill='#e9ddf5')
    draw.text((60, 46), 'M O O D I', font=font(28, True), fill=PURPLE)
    draw.text((60, 90), datetime.fromisoformat(day).strftime('%A, %d %B %Y'), font=font(23), fill=MUTED)
    draw.text((60, 140), 'My day in pictures', font=font(58, True), fill=INK)
    panels = [panel_info(g) for g in comic_groups(entries)]
    captions = captions_for(panels, report)
    footer = 150 if story else 120
    top = 250
    area = (60, top, 1020, height - footer - 30)
    if not panels:
        draw.rounded_rectangle(area, radius=30, fill='white')
        draw.text((100, top + 60), 'No check-ins yet. The comic draws itself', font=font(30), fill=MUTED)
        draw.text((100, top + 104), 'once MOODI has heard from you.', font=font(30), fill=MUTED)
    else:
        columns = 1 if len(panels) == 1 else 2
        rows = (len(panels) + columns - 1) // columns
        gap = 24
        cell_w = (area[2] - area[0] - gap * (columns - 1)) // columns
        cell_h = (area[3] - area[1] - gap * (rows - 1)) // rows
        for i, (info, caption) in enumerate(zip(panels, captions)):
            r, c = divmod(i, columns)
            if len(panels) == 3 and i == 2:          # last of three spans the full width
                box = (area[0], area[1] + r * (cell_h + gap), area[2], area[1] + r * (cell_h + gap) + cell_h)
            else:
                box = (area[0] + c * (cell_w + gap), area[1] + r * (cell_h + gap),
                       area[0] + c * (cell_w + gap) + cell_w, area[1] + r * (cell_h + gap) + cell_h)
            _panel(image, draw, box, info, caption, i + 1)
    step = (report or {}).get('result', {}).get('next_step') if report else None
    line = 'Next: ' + step if step else 'Next: one small check-in at a time.'
    lines = wrap(draw, line, font(25), 960, 2)
    y = height - footer + (10 if len(lines) > 1 else 24)
    for k, text in enumerate(lines):
        draw.text((60, y + 34 * k), text, font=font(25), fill=INK)
    draw.text((60, height - 34), 'Drawn by MOODI on this computer.', font=font(19), fill=MUTED)
    return image
