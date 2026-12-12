"""Original, code-drawn emotion companions, inspired by Inside Out's emotion cast.
No film stills or third-party artwork.

The cast (0.11)
Each feeling is a small chibi figure: a big head with shiny eyes, a round body,
bendy arms with hands, short legs with shoes, soft shading and an ink outline.

Animation
- Walking and running: the cycle is driven by the distance actually travelled.
  Feet lift and plant, arms swing, the body bobs, leans and squashes a little.
- Actions: 'land', 'wave', 'hop', 'jump', 'dance' and 'love' (hands to the
  heart, then thrown open; the desktop companion adds floating hearts).
- Idle: breathing, a gentle sway, blinking, looking around and small fidgets.
- Every feeling has its own way of moving (see STYLE).

Two ways to show a frame:
- 'canvas': Tk canvas shapes (used inside normal windows such as the check-in form).
- 'image':  the same shapes rendered with Pillow into one picture. The desktop
  companion uses this, because the see-through window outline can then be taken
  from the exact pixels on screen. Frames repeat in loops and are cached.

Two views of the same figure:
- 'stage':    the figure stands in the lower part of the square, with room above
              and beside it to jump, dance and raise its arms (desktop companion).
- 'portrait': the figure fills the square (forms, comic panels).
"""
import tkinter as tk
import math
import re
import time
from collections import OrderedDict
from .core import MOODS

HAIR = {'joy':'#5478a4', 'sadness':'#5074a4', 'anxiety':'#cb713e', 'anger':'#a84f58',
        'fear':'#71579c', 'disgust':'#4f8a62', 'calm':'#488f88', 'sleepy':'#5c6596',
        'motivated':'#b5467f', 'demotivated':'#6c677e', 'productive':'#6b8a2e', 'unproductive':'#8e7253'}
SHADOW = '#575063'
INK = '#3d3548'
SUPERSAMPLE = 3
CACHE_LIMIT = 420
GROUND = 210                # the floor line in the 240 x 240 design space
PIVOT = (120, GROUND)       # between the feet; tilt and squash happen around it
NECK = (120, 144)           # the head nods around this point
WALK_STEPS = 16             # frames per full walk cycle (two steps)
IDLE_LOOP = 4.8             # seconds; every idle motion repeats within this loop
IDLE_STEPS = 48             # idle frames per loop (10 per second)
PORTRAIT_ZOOM = 1.15
ARM_REACH = 52

# How each feeling moves.
#   cadence  walk cycles per distance (higher = shorter, quicker steps)
#   speed    walk duration factor (higher = slower entrance and exit)
#   bob/lift/arm/squash  size of body bob, foot lift, hand swing, footfall squash
#   lean/sway  forward lean and side-to-side sway while walking, in degrees
#   jitter   nervous shake; idle_*: the same ideas while standing
#   energy   how big the dance, jump and run are
STYLE = {
    'joy':     dict(cadence=1.1, speed=.9,  bob=7,   lift=8, arm=1.3, squash=.07, lean=4,  sway=3,
                    jitter=0,   idle_bob=3,   idle_sway=2,  breathe=.02,  idle_jitter=0,  bounce=True, energy=1.0),
    'sadness': dict(cadence=.8,  speed=1.4, bob=1.5, lift=3, arm=.35, squash=.02, lean=7,  sway=1.5,
                    jitter=0,   idle_bob=.6,  idle_sway=1,  breathe=.03,  idle_jitter=0,  droop=5, energy=.55),
    'anxiety': dict(cadence=1.6, speed=.85, bob=3,   lift=4, arm=.9,  squash=.04, lean=2,  sway=2,
                    jitter=1.4, idle_bob=1,   idle_sway=1,  breathe=.035, idle_jitter=1.1, energy=.9),
    'anger':   dict(cadence=1.0, speed=.95, bob=4,   lift=6, arm=1.6, squash=.1,  lean=8,  sway=1,
                    jitter=0,   idle_bob=1,   idle_sway=.5, breathe=.03,  idle_jitter=0,  tremble=True, energy=.85),
    'fear':    dict(cadence=1.4, speed=.9,  bob=2,   lift=7, arm=.7,  squash=.03, lean=-3, sway=2,
                    jitter=.6,  idle_bob=.8,  idle_sway=1,  breathe=.03,  idle_jitter=.5, glance=True, energy=.75),
    'disgust': dict(cadence=.95, speed=1.05, bob=2.5, lift=5, arm=.8,  squash=.04, lean=2,  sway=5,
                    jitter=0,   idle_bob=1,   idle_sway=3.5, breathe=.02, idle_jitter=0, energy=.7),
    'calm':    dict(cadence=1.0, speed=1.0, bob=4.5, lift=6, arm=1.0, squash=.05, lean=3,  sway=2,
                    jitter=0,   idle_bob=1.5, idle_sway=1.5, breathe=.025, idle_jitter=0, energy=.85),
    'sleepy':  dict(cadence=.75, speed=1.45, bob=2,  lift=2.5, arm=.3, squash=.03, lean=5,  sway=6,
                    jitter=0,   idle_bob=1,   idle_sway=4,  breathe=.03,  idle_jitter=0,  yawn=True, energy=.5),
    'motivated': dict(cadence=1.2, speed=.85, bob=6,  lift=8, arm=1.5, squash=.08, lean=6,  sway=2,
                    jitter=0,   idle_bob=2.5, idle_sway=1.5, breathe=.025, idle_jitter=0, bounce=True, energy=1.0),
    'demotivated': dict(cadence=.8, speed=1.45, bob=1.5, lift=2.5, arm=.3, squash=.02, lean=8, sway=2,
                    jitter=0,   idle_bob=.5,  idle_sway=1.5, breathe=.03,  idle_jitter=0, droop=6, energy=.5),
    'productive': dict(cadence=1.15, speed=.9, bob=4,  lift=6, arm=1.1, squash=.05, lean=4,  sway=1.5,
                    jitter=0,   idle_bob=1.5, idle_sway=1,  breathe=.02,  idle_jitter=0, energy=.85),
    'unproductive': dict(cadence=.85, speed=1.25, bob=2.5, lift=4, arm=.5, squash=.03, lean=1, sway=6,
                    jitter=0,   idle_bob=1,   idle_sway=4,  breathe=.025, idle_jitter=0, glance=True, energy=.6),
}
ACTION_MS = {'land': 420, 'wave': 1100, 'hop': 420, 'jump': 900, 'dance': 3600, 'love': 1500, 'turn': 320,
             'lie': 1100, 'getup': 900, 'cloudlie': 1700, 'cloudup': 1300, 'sitdown': 1100, 'standup': 900,
             'stretch': 1000, 'kiss': 2200, 'tickle': 1500, 'catch': 760, 'caught': 1300, 'miss': 1100,
             'turnback': 320}
BELLY_HANDS = ((8, -10), (8, -10))   # lying on its back (0.25): hands resting on the tummy
# Ways to rest: the action that starts it and the one that ends it.
REST_ACTIONS = {'lie': ('lie', 'getup'), 'cloud': ('cloudlie', 'cloudup'), 'meditate': ('sitdown', 'standup')}
SIT_DROP = 18               # how far the body comes down when sitting cross-legged
CLOUD_FLOAT = 14            # how high the cloud floats while MOODI naps on it
LIE_CENTRE = (143, 140)     # lying down turns the figure around this point, so it fits the window
CHEERFUL = ('joy', 'calm', 'motivated', 'productive')

# One frame is described by these values, in this order.
POSE_KEYS = ('mood', 'direction', 'bob', 'tilt', 'sx', 'sy', 'jump', 'f1', 'f2', 'h1', 'h2', 'nod',
             'look', 'eyes', 'mouth', 'yawn', 'zz', 'jitter', 'droop', 'spark', 'gait', 'profile', 'look_y', 'lie',
             'face', 'sit', 'cloud', 'float')
EYES_OPEN, EYES_BLINK, EYES_HAPPY, EYES_WINK = 0, 1, 2, 3
MOUTH_MOOD, MOUTH_GRIN, MOUTH_OH = 0, 1, 2


def pillow_available():
    try:
        from PIL import Image, ImageDraw, ImageTk  # noqa: F401
        return True
    except ImportError:
        return False


def quad_points(points, steps=12):
    """Tk-style smoothing for 3-point lines: a quadratic curve through the ends."""
    if len(points) != 3:
        return points
    (x0,y0),(x1,y1),(x2,y2) = points
    out = []
    for i in range(steps+1):
        t = i/steps
        out.append(((1-t)**2*x0 + 2*(1-t)*t*x1 + t*t*x2, (1-t)**2*y0 + 2*(1-t)*t*y1 + t*t*y2))
    return out


def ellipse_points(cx, cy, rx, ry, n=40, rot=0):
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for i in range(n):
        x, y = rx*math.cos(2*math.pi*i/n), ry*math.sin(2*math.pi*i/n)
        out.append((cx + x*ca - y*sa, cy + x*sa + y*ca))
    return out


_RUN = re.compile(b'\xff+')


def opaque_rectangles(alpha):
    """Rows of opaque pixels as (x, y, width, 1) rectangles for the window outline."""
    width, height = alpha.size
    data = alpha.point(lambda a: 255 if a >= 128 else 0).tobytes()
    result = []
    for y in range(height):
        row = data[y*width:(y+1)*width]
        if row.count(b'\xff'):
            for found in _RUN.finditer(row):
                result.append((found.start(), y, found.end()-found.start(), 1))
    return result


def ease(u):
    return u*u*(3-2*u)


def mix(first, second, amount):
    """Blend two '#rrggbb' colours; amount 0 gives the first, 1 the second."""
    a = [int(first[i:i+2], 16) for i in (1, 3, 5)]
    b = [int(second[i:i+2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(round(x + (y-x)*amount) for x, y in zip(a, b))


# ---- poses -------------------------------------------------------------------
def rest_pose(mood, direction=1):
    return dict(mood=mood, direction=direction, bob=0., tilt=0., sx=1., sy=1., jump=0.,
                f1=(0.,0.), f2=(0.,0.), h1=(0.,0.), h2=(0.,0.), nod=0., look=0, eyes=EYES_OPEN,
                mouth=MOUTH_MOOD, yawn=0., zz=-1, jitter=0., droop=0., spark=0, gait=0, profile=0, look_y=0., lie=0.,
                face='', sit=0., cloud=0., float=0.)


def walk_pose(P, step, run=False):
    """One frame of the walk (or run) cycle; step counts 0 .. WALK_STEPS-1."""
    st = STYLE[P['mood']]
    p = step / WALK_STEPS * 2*math.pi
    s, c = math.sin(p), math.cos(p)
    contact = 1 - abs(c)                 # both feet down
    P['droop'] = st.get('droop', 0)
    P['look'] = 1
    P['profile'] = 1                     # walking and running are seen from the side
    if run:
        e = .6 + .4*st['energy']
        lift = st['lift']*1.5 + 7*e
        P['f1'] = (s*13, max(0, c)*lift)
        P['f2'] = (-s*13, max(0, -c)*lift)
        P['jump'] = abs(c)*5*e                               # both feet leave the ground
        P['bob'] = -abs(c)*3
        P['sy'] = 1 - .05*contact; P['sx'] = 1 + .04*contact
        P['tilt'] = 9 + 4*e + 1.5*s
        P['nod'] = -5
        P['h1'] = (6 + s*11, -15 - s*7)                      # bent arms pump
        P['h2'] = (-2 - s*11, -15 + s*7)
        P['jitter'] = math.sin(p*7)*st['jitter']*.5
        P['gait'] = 1
        if P['mood'] in CHEERFUL:
            P['mouth'] = MOUTH_GRIN
    else:
        P['f1'] = (s*9, max(0, c)*st['lift'])
        P['f2'] = (-s*9, max(0, -c)*st['lift'])
        P['bob'] = -abs(c)*st['bob']
        P['sy'] = 1 - st['squash']*contact
        P['sx'] = 1 + st['squash']*contact*.8
        P['tilt'] = st['lean'] + st['sway']*s
        P['nod'] = -st['lean']*.4 + 1.5*s
        P['h1'] = (-s*8*st['arm'], -abs(s)*3*st['arm'])
        P['h2'] = (s*8*st['arm'], -abs(s)*3*st['arm'])
        P['jitter'] = math.sin(p*7)*st['jitter']
    if P['mood'] == 'sleepy':
        P['zz'] = step // 4
    return P


def idle_pose(P, i):
    """One frame of standing still; i counts 0 .. 3*IDLE_STEPS-1 (a three-loop script)."""
    st = STYLE[P['mood']]
    a = (i % IDLE_STEPS) / IDLE_STEPS * 2*math.pi
    P['bob'] = -(.5 + .5*math.sin(a*2))*st['idle_bob']
    if st.get('bounce'):
        P['bob'] = -abs(math.sin(a*3))*st['idle_bob']
    breath = math.sin(a*3)
    P['sy'] = 1 + st['breathe']*breath
    P['sx'] = 1 - st['breathe']*.6*breath
    P['tilt'] = st['idle_sway']*math.sin(a)
    P['nod'] = st['idle_sway']*.8*math.sin(a + 1)
    P['jitter'] = math.sin(i*2.7)*st['idle_jitter']
    P['droop'] = st.get('droop', 0)
    looks = [0,0,0,0,1,1,1,0,0,0,-1,-1,0,0,0,0,1,0,0,0,-1,-1,-1,0]
    if st.get('glance'):
        looks = [0,1,-1,0,1,0,-1,1,0,-1,0,1,0,-1,1,0,0,1,-1,0,1,-1,0,0]
    P['look'] = looks[i * len(looks) // (3*IDLE_STEPS)]
    blink_at = (6, 37, 70, 101, 130) if P['mood'] != 'anxiety' else (6, 20, 37, 55, 70, 88, 101, 120, 130)
    if i in blink_at:
        P['eyes'] = EYES_BLINK
    if 80 <= i < 92:                                 # a small fidget of the front hand
        u = (i-80)/12
        P['h2'] = (3*math.sin(u*math.pi*4), -9*math.sin(u*math.pi))
    if st.get('tremble') and 112 <= i < 124:
        P['jitter'] = 1.6 if i % 2 else -1.6
    if st.get('yawn'):
        if 60 <= i < 84:                             # a big yawn and stretch
            u = math.sin((i-60)/24*math.pi)
            P['yawn'] = u
            P['h1'] = (-14*u, -46*u); P['h2'] = (14*u, -46*u)
            P['sy'] += .04*u; P['tilt'] = -2*u
        P['zz'] = (i // 8) % 4
    return P


def action_pose(P, name, u):
    """Change pose P for a short action; u runs from 0 to 1."""
    st = STYLE[P['mood']]
    e = st['energy']
    cheerful = P['mood'] in CHEERFUL
    up = lambda k=1.: ((-22*k, -58*k), (22*k, -58*k))        # both arms up and out
    if name == 'lie':
        # Lie down for a rest: tip back slowly onto the ground, eyes closing on the way.
        # (0.25) It turns to the side first, so it lies on its back, face up.
        k = ease(u)
        P.update(lie=k, profile=ease(min(1, u*2.5)), bob=0, tilt=0, nod=0, look=0, look_y=0, jitter=0, droop=0,
                 yawn=.6*math.sin(min(1, u*2.5)*math.pi))
        if u > .6:
            P['face'] = 'asleep'
        P['h1'] = (BELLY_HANDS[0][0]*k, BELLY_HANDS[0][1]*k); P['h2'] = (BELLY_HANDS[1][0]*k, BELLY_HANDS[1][1]*k)
    elif name == 'getup':
        # Wake up: a stretch while still lying, then sit up and stand.
        k = 1 - ease(min(1, u/.75))
        P.update(lie=k, profile=1 - ease(max(0, (u-.5)/.45)), bob=0, tilt=0, nod=0, jitter=0, droop=0, look_y=0)
        if u < .3:
            s = math.sin(u/.3*math.pi)
            P['eyes'] = EYES_BLINK
            P['h1'] = (8 - 22*s, -10 - 30*s); P['h2'] = (8 + 6*s, -10 - 30*s); P['yawn'] = s
        elif u > .8:
            r = math.sin((u-.8)/.2*math.pi)
            P.update(sy=1 - .08*r, sx=1 + .06*r)
    elif name == 'land':
        # Stop walking and turn to face the user. 'profile' runs from 1 (seen from the
        # side) to 0 (seen from the front); the drawing passes through every angle in
        # between, so the head and body really turn instead of flipping.
        k = math.sin(u*math.pi)*(1-u*.4)
        angle = 1 - ease(min(1, u/.8))
        P.update(sy=1 - .1*k, sx=1 + .08*k, bob=0, tilt=0, nod=3*k, profile=angle, look=1 if angle > .4 else 0)
        P['h1'] = (-8*k*(1-angle), -4*k); P['h2'] = (8*k*(1-angle), -4*k)
    elif name == 'turn':
        # Turn from facing the user to the side, ready to walk off.
        P.update(bob=0, tilt=0, eyes=EYES_OPEN, profile=ease(u), look=1)
    elif name == 'turnback':
        # (0.29) Turn from the side back round to face the user (after running, before a leap).
        P.update(bob=0, tilt=0, eyes=EYES_OPEN, profile=1 - ease(u), look=1 - ease(u))
    elif name == 'hop':
        P['tilt'] = 0
        if u < .25:                                          # crouch
            k = math.sin(u/.25*math.pi/2)
            P.update(sy=1 - .12*k, sx=1 + .09*k, bob=0)
        elif u < .8:                                         # up and down
            k = math.sin((u-.25)/.55*math.pi)
            P.update(jump=18*k, bob=0, sy=1 + .06*k, sx=1 - .04*k)
            P['h1'] = (-8*k, -18*k); P['h2'] = (8*k, -18*k)
            P['f1'] = (0, 3*k); P['f2'] = (0, 3*k)
        else:                                                # land
            k = math.sin((u-.8)/.2*math.pi)
            P.update(sy=1 - .1*k, sx=1 + .08*k, bob=0)
    elif name == 'jump':
        height = 16 + 10*e
        P.update(tilt=0, look=0, droop=0, yawn=0)
        if u < .22:                                          # wind up
            k = math.sin(u/.22*math.pi/2)
            P.update(sy=1 - .17*k, sx=1 + .12*k, bob=0, nod=4*k)
            P['h1'] = (-10*k, 4*k); P['h2'] = (10*k, 4*k)
        elif u < .78:                                        # in the air
            v = (u-.22)/.56
            k = math.sin(v*math.pi)
            a1, a2 = up(.6 + .4*k)
            P.update(jump=height*k, bob=0, sy=1 + .05*k, sx=1 - .04*k, nod=-4*k,
                     h1=a1, h2=a2, eyes=EYES_HAPPY, spark=1 + int(v*3) % 3)
            P['f1'] = (-3*k, 7*k); P['f2'] = (3*k, 7*k)      # knees tucked
            if cheerful:
                P['mouth'] = MOUTH_GRIN
        else:                                                # land and settle
            k = math.sin((u-.78)/.22*math.pi)
            P.update(sy=1 - .14*k, sx=1 + .11*k, bob=0, nod=3*k)
            P['h1'] = (-12*k, -6*k); P['h2'] = (12*k, -6*k)
    elif name == 'wave':
        r = ease(min(1, u*5, (1-u)*5))                       # raise, wave, lower
        swing = math.sin(u*math.pi*7)
        P.update(h2=(r*(36 + 9*swing), -r*(50 + 6*swing)), yawn=0, tilt=-2.5*r*swing, nod=3*r,
                 look=0, eyes=EYES_OPEN, bob=-1.5*r*abs(swing), droop=P['droop']*(1-r))
        if cheerful and r > .5:
            P['mouth'] = MOUTH_GRIN
    elif name == 'love':
        P.update(look=0, droop=0, yawn=0, eyes=EYES_HAPPY, tilt=0)
        if cheerful:
            P['mouth'] = MOUTH_GRIN
        if u < .3:                                           # hands to the heart
            k = ease(u/.3)
            P.update(h1=(17*k, -14*k), h2=(-17*k, -14*k), sy=1 - .06*k, sx=1 + .05*k, nod=5*k, bob=0)
        elif u < .82:                                        # thrown open, with a bounce
            k = ease(min(1, (u-.3)/.12))
            wobble = math.sin((u-.3)/.52*math.pi*3)
            a1, a2 = up()
            P.update(h1=(17 + (a1[0]-17)*k, -14 + (a1[1]+14)*k + 3*wobble),
                     h2=(-17 + (a2[0]+17)*k, -14 + (a2[1]+14)*k + 3*wobble),
                     sy=1 + .04*k, sx=1 - .03*k, nod=-4*k, bob=-3*abs(wobble)*e,
                     jump=6*e*abs(wobble), spark=1 + int((u-.3)*12) % 3)
        else:                                                # arms back down
            k = 1 - ease((u-.82)/.18)
            a1, a2 = up(k)
            P.update(h1=a1, h2=a2, bob=0)
    elif name == 'kiss':
        # A flying kiss (0.28): a hand to the lips, a kiss blown out towards you, then the hand down.
        P.update(look=0, droop=0, yawn=0, tilt=0, bob=0)
        if u < .32:                                          # hand to the lips, eyes closing
            k = ease(u/.32)
            P.update(h2=(-6*k, -46*k), nod=2*k, sy=1 - .03*k)
            P['face'] = 'kissing'
        elif u < .62:                                        # and blown out, with a little lean
            k = ease((u-.32)/.3)
            P.update(h2=(-6 + 46*k, -46 + 2*k), tilt=-3*k, nod=2 - 5*k, jump=3*math.sin(k*math.pi)*e,
                     spark=1 + int(u*10) % 3)
            P['face'] = 'kissing' if k < .5 else 'in_love'
        else:                                                # a happy face, the hand coming down
            k = 1 - ease((u-.62)/.38)
            P.update(h2=(40*k, -44*k), tilt=-3*k, nod=-3*k)
            P['face'] = 'in_love'
    elif name == 'tickle':
        # (0.29) The pointer on its belly: giggling, hands on the tummy, squirming like a tickled child.
        k = ease(min(1, u*6, (1-u)*5))
        wiggle = math.sin(u*math.pi*9)
        P.update(h1=(15*k, -5*k + 3*wiggle*k), h2=(-15*k, -5*k - 3*wiggle*k), tilt=7*wiggle*k,
                 sx=1 + .05*k*math.sin(u*math.pi*14), sy=1 - .06*k*abs(wiggle), nod=4*k,
                 jump=4*k*abs(math.sin(u*math.pi*5)), bob=0, look=0, droop=0, yawn=0)
        P['f1'] = (-2*k*abs(wiggle), 3*k); P['f2'] = (2*k*abs(wiggle), 3*k)     # knees in, wriggling
        P['face'] = 'laughing'
    elif name == 'catch':
        # (0.29) Reaching up to catch the pointer: a crouch, both arms up, hands closing at the top.
        P.update(bob=0, look=0, droop=0, yawn=0, tilt=0)
        if u < .3:                                           # crouch, arms back
            k = ease(u/.3)
            P.update(sy=1 - .12*k, sx=1 + .08*k, nod=4*k, h1=(-6*k, 6*k), h2=(6*k, 6*k))
            P['face'] = 'excited'
        elif u < .75:                                        # stretch up, hands coming together
            k = ease((u-.3)/.45)
            P.update(sy=.88 + .2*k, sx=1.08 - .12*k, nod=4 - 9*k,
                     h1=(-6 + (-10 + 6)*k, 6 - 72*k), h2=(6 + (10 - 6)*k, 6 - 72*k), spark=1 + int(u*9) % 3)
            P['face'] = 'excited'
        else:                                                # hands closed, pulled in to the chest
            k = ease((u-.75)/.25)
            P.update(sy=1.08 - .08*k, sx=.96 + .04*k, nod=-5 + 5*k,
                     h1=(-10 + 27*k, -66 + 52*k), h2=(10 - 27*k, -66 + 52*k))
            P['face'] = 'amazed'
    elif name == 'caught':
        # (0.29) Got it! Hugging the pointer, laughing and hopping.
        hop = abs(math.sin(u*math.pi*3))
        P.update(h1=(17, -14), h2=(-17, -14), jump=7*hop*e, sy=1 + .04*hop, sx=1 - .03*hop, nod=-3*hop,
                 tilt=4*math.sin(u*math.pi*2), bob=0, look=0, droop=0, spark=1 + int(u*12) % 3)
        P['face'] = 'laughing'
    elif name == 'miss':
        # (0.29) Missed it: a little shrug, palms up, and a pout.
        k = ease(min(1, u*4, (1-u)*3))
        P.update(h1=(-20*k, -18*k), h2=(20*k, -18*k), tilt=6*k, nod=3*k, sy=1 - .03*k, bob=0, look=0)
        P['face'] = 'confused' if u < .5 else 'jealous'
    elif name == 'cloudlie':
        # A little cloud puffs up under MOODI, which lies down on it and floats up.
        c = ease(min(1, u/.35))
        k = ease(min(1, max(0, (u-.25)/.5)))
        P.update(cloud=c, lie=k, profile=ease(min(1, max(0, (u-.2)/.3))), float=CLOUD_FLOAT*ease(max(0, (u-.55)/.45)),
                 bob=0, tilt=0, nod=0, look=0, look_y=0, jitter=0, droop=0,
                 yawn=.6*math.sin(min(1, max(0, u-.2)*2.5)*math.pi))
        if u > .6:
            P['face'] = 'asleep'
        P['h1'] = (BELLY_HANDS[0][0]*k, BELLY_HANDS[0][1]*k); P['h2'] = (BELLY_HANDS[1][0]*k, BELLY_HANDS[1][1]*k)
    elif name == 'cloudup':
        # Float down, sit up and stand; the cloud puffs away.
        k = 1 - ease(min(1, u/.6))
        P.update(lie=k, profile=1 - ease(max(0, (u-.45)/.4)), float=CLOUD_FLOAT*(1 - ease(min(1, u/.4))),
                 cloud=1 - ease(max(0, (u-.55)/.45)), bob=0, tilt=0, nod=0, jitter=0, droop=0, look_y=0)
        if u < .25:
            s = math.sin(u/.25*math.pi)
            P['eyes'] = EYES_BLINK
            P['h1'] = (8 - 22*s, -10 - 30*s); P['h2'] = (8 + 6*s, -10 - 30*s); P['yawn'] = s
    elif name == 'stretch':
        # A big stretch, standing: arms up, up on the toes, a yawn.
        s = math.sin(u*math.pi)
        P.update(h1=(-20*s, -60*s), h2=(20*s, -60*s), sy=1 + .05*s, sx=1 - .03*s, yawn=s, tilt=0, nod=-3*s, look=0)
        P['eyes'] = EYES_BLINK if s > .5 else P['eyes']
    elif name == 'sitdown':
        # Sit down cross-legged on a small mat, hands on the knees, eyes closing.
        k = ease(u)
        P.update(sit=k, bob=0, tilt=0, nod=0, look=0, look_y=0, jitter=0, droop=0, yawn=0)
        P['h1'] = (-7.8*k, 9*k); P['h2'] = (7.8*k, 9*k)
        if u > .55:
            P['face'] = 'meditate'
    elif name == 'standup':
        k = 1 - ease(min(1, u/.7))
        P.update(sit=k, bob=0, tilt=0, nod=0, jitter=0, droop=0, look_y=0)
        P['h1'] = (-7.8*k, 9*k); P['h2'] = (7.8*k, 9*k)
        if u > .75:
            r = math.sin((u-.75)/.25*math.pi)
            P.update(sy=1 - .07*r, sx=1 + .05*r)
    elif name == 'dance':
        beat = u*12                                          # twelve beats
        b = beat % 1
        hit = abs(math.sin(math.pi*beat))                    # one bounce per beat
        P.update(look=0, droop=0, yawn=0, eyes=EYES_HAPPY, bob=-5*e*hit,
                 sy=1 - .05*(1-hit), sx=1 + .04*(1-hit))
        if cheerful:
            P['mouth'] = MOUTH_GRIN
        if beat < 4:                                         # side to side, one arm up at a time
            a = math.sin(math.pi*beat)
            left, right = max(a, 0), max(-a, 0)
            P.update(tilt=6*e*a, nod=-5*e*a, jitter=5*e*a,
                     h1=(-22*left, -56*left), h2=(22*right, -56*right),
                     f1=(0, 5*e*right), f2=(0, 5*e*left))
        elif beat < 8:                                       # both arms up, little hops
            sway = math.sin(2*math.pi*beat)
            a1, a2 = up()
            P.update(h1=(a1[0] + 7*sway, a1[1]), h2=(a2[0] + 7*sway, a2[1]),
                     jump=9*e*hit, bob=0, tilt=3*sway, nod=3*sway,
                     f1=(0, 3*hit), f2=(0, 3*hit), spark=1 + int(beat*2) % 3)
        elif beat < 10:                                      # a twirl: two spins
            turn = (beat-8)                                  # 0 .. 2
            c = math.cos(math.pi*turn*2)
            P['sx'] = max(.18, abs(c))
            if c < 0:
                P['direction'] = -P['direction']
            P.update(h1=(-20, -22), h2=(20, -22), jump=4*e, bob=0, eyes=EYES_OPEN, tilt=0)
        else:                                                # finish: one arm up, a wink
            k = ease(min(1, (beat-10)/.4, (12-beat)/.5))
            P.update(h2=(26*k, -60*k), h1=(8*k, -10*k), tilt=-5*k, nod=6*k, bob=-2*k*hit,
                     eyes=EYES_WINK if k > .5 else EYES_OPEN, spark=1 + int(beat*3) % 3 if k > .5 else 0,
                     sy=1, sx=1, f2=(4*k, 0))
    return P


# ---- facial expressions (0.24) -------------------------------------------------
# Each face: eyes, brows, mouth, extras (small drawings around the head), and the
# hands and head that go with it. Hand offsets use the same units as h1/h2.
EXPRESSIONS = {
    'happy':       dict(eyes='open',   brows='',           mouth='grin',   extras=('blush',)),
    'sad':         dict(eyes='small',  brows='sad',        mouth='frown',  extras=('tear',), nod=5, droop=3),
    'angry':       dict(eyes='open',   brows='angry',      mouth='teeth',  extras=('vein',),
                        h1=(1, 5), h2=(-1, 5), shake=1.2),
    'surprised':   dict(eyes='wide',   brows='raised',     mouth='O',      extras=('pop',),
                        h1=(-4.3, -27), h2=(4.3, -27), nod=-3),
    'scared':      dict(eyes='wide',   brows='worried',    mouth='teeth',  extras=('sweat', 'gloom'),
                        h1=(1, -45), h2=(-1, -45), shake=1.4),
    'excited':     dict(eyes='big',    brows='raised',     mouth='laugh',  extras=('sparkles', 'blush'),
                        h1=(-15, -41), h2=(15, -41), bounce=5),
    'tired':       dict(eyes='tired',  brows='sad',        mouth='oh',     extras=('sweat',), nod=6, droop=5),
    'confused':    dict(eyes='open',   brows='one_up',     mouth='wavy',   extras=('question',),
                        h2=(3.5, -72), tilt=-7),
    'thinking':    dict(eyes='up',     brows='one_up',     mouth='smirk',  extras=('dots',),
                        h2=(-11, -37), tilt=-4, nod=-3),
    'worried':     dict(eyes='small',  brows='worried',    mouth='wavy',   extras=('sweat',),
                        h1=(10, -17), h2=(-10, -17)),
    'bored':       dict(eyes='half',   brows='flat',       mouth='flat',   extras=(),
                        h2=(2.6, -49), tilt=8, droop=3),
    'relaxed':     dict(eyes='closed', brows='',           mouth='smile',  extras=('blush',), sway=2),
    'proud':       dict(eyes='happy',  brows='raised',     mouth='smirk',  extras=('sparkles',),
                        h1=(3.5, -1), h2=(-3.5, -1), nod=-7),
    'shy':         dict(eyes='down',   brows='worried',    mouth='small',  extras=('blush',),
                        h1=(9.6, 5), h2=(-9.6, 5), tilt=5, nod=4),
    'embarrassed': dict(eyes='squint', brows='worried',    mouth='wavy',   extras=('big_blush', 'sweat'),
                        h1=(-2.6, -51), h2=(2.6, -51)),
    'disgusted':   dict(eyes='half',   brows='angry',      mouth='yuck',   extras=(),
                        h1=(-1.7, -37), h2=(1.7, -37), tilt=-6),
    'amazed':      dict(eyes='star',   brows='raised',     mouth='O',      extras=('sparkles',), nod=-4),
    'in_love':     dict(eyes='heart',  brows='',           mouth='grin',   extras=('blush', 'hearts'), sway=3),
    'laughing':    dict(eyes='happy',  brows='',           mouth='laugh',  extras=('blush', 'joy_tears', 'ha'),
                        h1=(8.7, -5), h2=(-8.7, -5), shake=2.5, nod=-4),
    'crying':      dict(eyes='squint', brows='sad',        mouth='cry',    extras=('tears',),
                        h1=(4.3, -59), h2=(-4.3, -59), shake=.8),
    'determined':  dict(eyes='open',   brows='determined', mouth='set',    extras=('fire',),
                        h1=(1, 5), h2=(3.5, -57)),
    'hopeful':     dict(eyes='up',     brows='worried',    mouth='small',  extras=('sparkles',),
                        h1=(10.4, -37), h2=(-10.4, -37), nod=-3),
    'sleepy':      dict(eyes='closed', brows='',           mouth='yawn',   extras=('zz',),
                        h2=(-3.5, -61), droop=5, sway=3),
    'cheeky':      dict(eyes='wink',   brows='raised',     mouth='tongue', extras=('blush',), tilt=-5),
    'jealous':     dict(eyes='side',   brows='angry',      mouth='pout',   extras=('gloom',),
                        h1=(18, -11), h2=(-18, -11), tilt=4),
    # used while resting, and for the flying kiss
    'kissing':     dict(eyes='closed', brows='',           mouth='pout',   extras=('blush',)),
    'asleep':      dict(eyes='closed', brows='',           mouth='small',  extras=()),
    'meditate':    dict(eyes='closed', brows='',           mouth='small',  extras=('blush',)),
}
FACES = tuple(name for name in EXPRESSIONS if name not in ('asleep', 'meditate', 'kissing'))
FACE_NAMES = {name: name.replace('_', ' ').capitalize() for name in FACES}
# The face that goes with each feeling of a check-in.
MOOD_FACE = {'joy': 'happy', 'sadness': 'sad', 'anxiety': 'worried', 'anger': 'angry', 'fear': 'scared',
             'disgust': 'disgusted', 'calm': 'relaxed', 'sleepy': 'sleepy', 'motivated': 'determined',
             'demotivated': 'tired', 'productive': 'proud', 'unproductive': 'confused'}


def expression_pose(P, name, t):
    """Put the face `name` on pose P, with its hands and a little life; t is seconds shown."""
    spec = EXPRESSIONS[name]
    P['face'] = name
    P['look'] = P['look_y'] = 0
    P['eyes'] = EYES_OPEN
    P['mouth'] = MOUTH_MOOD
    P['yawn'] = 0
    settle = ease(min(1, t / .35))                         # hands and head move there quickly, not in one jump
    for key in ('h1', 'h2'):
        if key in spec:
            tx, ty = spec[key]
            P[key] = (P[key][0] + (tx - P[key][0])*settle, P[key][1] + (ty - P[key][1])*settle)
    P['tilt'] = P['tilt']*.4 + spec.get('tilt', 0)*settle
    P['nod'] = P['nod']*.4 + spec.get('nod', 0)*settle
    P['droop'] = spec.get('droop', 0)
    if spec.get('shake'):
        P['jitter'] = math.sin(t*38)*spec['shake']
    if spec.get('bounce'):
        P['bob'] = -abs(math.sin(t*7))*spec['bounce']
    if spec.get('sway'):
        P['tilt'] += math.sin(t*2.2)*spec['sway']
    if name == 'laughing':
        P['tilt'] += math.sin(t*16)*3
    if 'sparkles' in spec['extras'] or 'hearts' in spec['extras']:
        P['spark'] = 1 + int(t*3) % 3
    if 'zz' in spec['extras'] or 'dots' in spec['extras']:
        P['zz'] = int(t*2.5) % 4
    return P


def freeze(P):
    """Round a pose so equal-looking frames compare equal (and can be cached)."""
    q = lambda v, s=.5: round(v/s)*s
    pair = lambda v: (q(v[0], 1), q(v[1], 1))
    return (P['mood'], P['direction'], q(P['bob']), q(P['tilt']), q(P['sx'], .01), q(P['sy'], .01),
            q(P['jump'], 1), pair(P['f1']), pair(P['f2']), pair(P['h1']), pair(P['h2']), q(P['nod'], 1),
            q(P['look'], .25), P['eyes'], P['mouth'], q(P['yawn'], .1), P['zz'], q(P['jitter']), q(P['droop'], 1),
            P['spark'], P['gait'], q(P['profile'], .05), q(P['look_y'], .25), q(P['lie'], .05),
            P['face'], q(P['sit'], .05), q(P['cloud'], .05), q(P['float'], 1))


# ---- drawing -------------------------------------------------------------------
def build_ops(pose, halo=False, shadow=True, view='stage'):
    """Describe one frame as polygons and lines in a 240 x 240 design space.

    Shapes: ('poly', points, fill, tag, outline, outline_width)
            ('line', points, colour, width)"""
    P = dict(zip(POSE_KEYS, pose))
    mood, direction = P['mood'], P['direction']
    bob, tilt, sx, sy, jump = P['bob'], P['tilt'], P['sx'], P['sy'], P['jump']
    jitter, droop, look = P['jitter'], P['droop'], P['look']
    color = MOODS[mood][2]
    hair = HAIR[mood]
    shade = mix(color, '#6a4a86', .24)
    light = mix(color, '#ffffff', .38)
    hair_light = mix(hair, '#ffffff', .3)
    blush = mix(color, '#f0708c', .5)
    px, py = PIVOT
    ca, sa = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cn, sn = math.cos(math.radians(P['nod'])), math.sin(math.radians(P['nod']))
    zoom = PORTRAIT_ZOOM if view == 'portrait' else 1
    turn = float(P['profile'])           # 0 = seen from the front, 1 = from the side (facing right), or in between
    prof = turn > .55                    # nearer the side view than the front view
    def tw(front, side_value):
        """A measurement part-way between its front-view and side-view value."""
        return front + (side_value - front)*turn

    sit = float(P['sit'])
    drop = SIT_DROP*sit                                      # sitting brings the whole body down
    def body(x, y):
        x = px + (x-px)*sx; y = py + (y-py)*sy                 # squash
        dx, dy = x-px, y-py
        x, y = px + dx*ca - dy*sa, py + dx*sa + dy*ca          # lean / sway
        return x + jitter, y + bob - jump + drop
    def head(x, y):
        dx, dy = x-NECK[0], y-NECK[1]
        return body(NECK[0] + dx*cn - dy*sn, NECK[1] + dx*sn + dy*cn + droop)
    def ground(x, y):
        return px + (x-px)*sx + jitter*.6, y - jump
    def plain(x, y):
        return x, y
    lie = float(P['lie'])
    la = math.radians(90*lie)
    lc, ls = math.cos(la), math.sin(la)
    lift = float(P['float'])
    def final(points, upright=False, grounded=False):
        out = []
        for x, y in points:
            if lie and not upright:                                # lying down: the whole figure turns over
                dx, dy = x - LIE_CENTRE[0], y - LIE_CENTRE[1]
                x, y = LIE_CENTRE[0] + dx*lc + dy*ls, LIE_CENTRE[1] - dx*ls + dy*lc
            if not grounded:
                y -= lift                                          # floating on the cloud
            x, y = px + (x-px)*zoom, py + 2 + (y-py-2)*zoom
            out.append((240-x, y) if direction < 0 else (x, y))
        return out

    ops = []
    def poly(points, fill, mapper=body, outline=None, width=2.2, tag=None):
        ops.append(('poly', final([mapper(*p) for p in points]), fill, tag, outline, width*zoom))
    def line(points, fill, width, mapper=body, smooth=False, edge=None):
        pts = quad_points(points) if smooth else points
        mapped = final([mapper(*p) for p in pts])
        if edge:
            ops.append(('line', mapped, edge, (width + 4.4)*zoom))
        ops.append(('line', mapped, fill, width*zoom))
    def oval(cx, cy, rx, ry, fill, mapper=body, outline=None, width=2.2, rot=0):
        poly(ellipse_points(cx, cy, rx, ry, rot=rot), fill, mapper, outline, width)
    def blob(cx, cy, rx, ry, mapper):
        """A shaded round form: darker rim low on the right, lit from the top left."""
        pts = ellipse_points(cx, cy, rx, ry)
        poly(pts, shade, mapper)
        poly(ellipse_points(cx - 2.2, cy - 2.2, rx - 3.2, ry - 3.2), color, mapper)
        ops.append(('line', final([mapper(*p) for p in pts + pts[:2]]), INK, 2.2*zoom))

    if halo:
        ops.append(('poly', ellipse_points(120, 113.5, 92, 93.5), '#eee7f6', None, None, 0))
        ops.append(('poly', ellipse_points(120.5, 213, 56, 7), '#e1d6ee', None, None, 0))
    elif shadow:
        # Ground shadow: stays on the ground and shrinks while the body is up.
        k = max(.5, 1 - (jump + lift*1.5 - min(bob, 0)*.5)/80)
        pts = ellipse_points(120 + jitter*.5 + 4*lie + 16*P['cloud'], GROUND + 3,
                             37*k*(.5 + .5*sx) + 52*lie + 30*sit, 6.5*(.55 + .45*k))
        ops.append(('poly', final(pts, upright=True, grounded=True), SHADOW, 'shadow', None, 0))
    if sit > .02:                                            # a small round mat to sit on
        pts = ellipse_points(120, GROUND + 1, 70*min(1, sit*1.6), 9*min(1, sit*1.6))
        ops.append(('poly', final(pts, upright=True), '#9fd0ea', None, INK, 2*zoom))
        pts = ellipse_points(120, GROUND - 1, 54*min(1, sit*1.6), 5*min(1, sit*1.6))
        ops.append(('poly', final(pts, upright=True), '#c3e3f3', None, None, 0))
    cloud = float(P['cloud'])
    CLOUD = [(-82, 8, 21), (-58, -10, 30), (-22, -22, 36), (20, -21, 35), (56, -8, 29), (80, 8, 20)]
    def puffs(parts, fill, grow=0., dy=0.):
        for cx, cy, r in parts:
            pts = ellipse_points(132 + cx*cloud, 198 + (cy + dy)*cloud, (r + grow)*cloud, (r*.82 + grow)*cloud)
            ops.append(('poly', final(pts, upright=True), fill, None, None, 0))
    if cloud > .02:                                          # the cloud, behind MOODI
        puffs(CLOUD, INK, 2.2)
        puffs(CLOUD, '#ffffff')
        puffs([(-36, 6, 30), (8, 4, 34), (48, 8, 26)], '#e8eef8', dy=4)

    # Arms: a bendy curve from the shoulder to the hand.
    def arm(side, offset):
        # From the side both arms hang at the middle and swing front to back.
        shoulder = (120 + tw(18, 2)*side, 154)
        rest = (120 + tw(30, 2)*side, tw(177, 180))
        offset = (offset[0]*tw(1, 1.5 if P['gait'] else 2.3), offset[1])
        tx, ty = rest[0] + offset[0] - shoulder[0], rest[1] + offset[1] - shoulder[1]
        d = math.hypot(tx, ty) or 1
        if d > ARM_REACH:
            tx, ty, d = tx*ARM_REACH/d, ty*ARM_REACH/d, ARM_REACH
        hand = (shoulder[0] + tx, shoulder[1] + ty)
        nx, ny = -ty/d, tx/d                                  # elbows bend away from the body
        if (nx > 0) if prof else (nx*side < 0 or (abs(nx) < .2 and ny < 0)):
            nx, ny = -nx, -ny                                 # in side view the elbow points backwards
        bend = math.sqrt(max(0, (ARM_REACH/2)**2 - (d/2)**2))*.42
        elbow = ((shoulder[0] + hand[0])/2 + nx*bend, (shoulder[1] + hand[1])/2 + ny*bend)
        control = (2*elbow[0] - (shoulder[0] + hand[0])/2, 2*elbow[1] - (shoulder[1] + hand[1])/2)
        in_front = side == 1 if prof else (hand[1] < 150 or abs(hand[0]-120) < 26)
        skin = shade if prof and side == -1 else color        # the far arm is a little darker
        def draw():
            line([shoulder, control, hand], skin, 9.5, smooth=True, edge=INK)
            oval(hand[0], hand[1], 7.4, 7.4, skin, outline=INK)
            if skin == color:
                oval(hand[0] - 1.6, hand[1] - 1.8, 3, 2.6, light)
        return in_front, draw
    arms = [arm(-1, P['h1']), arm(1, P['h2'])]
    for in_front, draw in arms:
        if not in_front:
            draw()

    # Legs and shoes. Feet stay on the ground: they only step and lift (or rise in a jump).
    lean = 2.5 if P['gait'] or P['f1'] != (0, 0) or P['f2'] != (0, 0) else 0
    def foot_x(side, step_x):
        # From the side the legs are one behind the other and stride front to back.
        return 120 + tw(12, 2)*side + step_x*tw(1, 1.8)
    def crossed_shins():
        # Cross-legged: the shins cross in front of the body, feet tucked in.
        for side, low in ((1, 0), (-1, 5)):                 # the far shin a little higher, the near one lower
            knee = (120 + 46*side, GROUND - 7)
            ankle = (120 - 22*side, GROUND - 9 + low)
            line([knee, ((knee[0] + ankle[0])/2, GROUND - 3 + low), ankle], shade, 10.5, mapper=plain, smooth=True, edge=INK)
            oval(ankle[0] - 7*side, ankle[1] - 1, 9, 6, hair, mapper=plain, outline=INK, rot=-25*side)
    if sit >= .5:
        for side in (-1, 1):                                  # thighs, out to the knees
            hip = body(120 + 12*side, 186)
            knee = (120 + 46*side, GROUND - 7)
            line([hip, ((hip[0] + knee[0])/2, hip[1] + 3), knee], shade, 12, mapper=plain, smooth=True, edge=INK)
    else:
        for (step_x, lift_), side in ((P['f1'], -1), (P['f2'], 1)):
            hip = body(120 + tw(9, 3)*side, 183)
            fx, fy = ground(foot_x(side, step_x), 203.5 - lift_)
            knee = ((hip[0] + fx)/2 + lift_*.45 + 14*sit*side, (hip[1] + fy)/2)
            line([hip, knee, (fx, fy)], shade, 10, mapper=plain, smooth=True, edge=INK)
        for (step_x, lift_), side in ((P['f1'], -1), (P['f2'], 1)):
            fx, fy = ground(foot_x(side, step_x), 204 - lift_)
            oval(fx + tw(lean*.6 + side*1.5, 5*sx), fy, tw(11.5, 13)*(.4 + .6*sx), 6.6, hair,
                 mapper=plain, outline=INK, rot=-lift_*1.6 if lean else 0)

    # Body, with a lighter tummy.
    blob(120, 165, tw(25, 22), 24, body)
    oval(tw(120, 127), 171, tw(13, 10), 12.5, light)
    if sit >= .5:
        crossed_shins()
    # Hair behind the head, then the head (with a small nose when seen from the side).
    oval(tw(119.6, 113.6), 103, 51, 42, hair, head, outline=INK)
    if turn:                                                 # the nose comes out from behind the cheek as the head turns
        oval(tw(140, 165), 118.5, 5, 4, color, head, outline=INK)
    blob(120, 108, 45, 39, head)
    oval(99, 86, 11, 5, light, head, rot=-28)

    def old(x, y):
        """Hair shapes use the first cast's coordinates, fitted to the new head.
        From the side the hair sits further back, and things worn on one side
        (the nightcap's tail, the pencil) hang behind the head."""
        x, y = 120 + (x-120.5)*.86, 108 + (y-103)*.77
        if turn:
            if prof and mood in ('sleepy', 'productive') and lie < .5:   # lying on its back, it stays in front
                x = 240 - x                                   # swings round to the back in one go
            x = 120 + (x-120)*tw(1, .96) - 7*turn
        return x, y
    def lock(*coords, fill=hair, edge=INK):
        poly([old(coords[i], coords[i+1]) for i in range(0, len(coords), 2)], fill, head, outline=edge)
    def spike(*coords):
        """A tuft that grows out of the hair: outlined on its two free sides only."""
        pts = [old(coords[i], coords[i+1]) for i in range(0, len(coords), 2)]
        poly(pts, hair, head)
        line(pts, INK, 2.2, head)
    if mood == 'anxiety':
        for x, y in [(73,35),(94,20),(113,31),(132,15),(151,30),(169,43)]:
            spike(x-12,70, x,y, x+12,70)
    elif mood == 'joy':
        lock(62,79, 79,31, 100,46, 118,27, 131,49, 161,38, 177,80, 151,66, 138,76, 111,55, 88,73)
    elif mood == 'anger':
        for x in (83,105,127,149):
            lock(x,60, x+5,24, x+18,60, fill='#f8bf62')
    elif mood in ('sadness', 'disgust'):
        ox, oy = old(86, 76.5)
        oval(ox, oy, 25, 23.5, hair, head, outline=INK)
        lock(70,60, 74,141, 59,119, 55,87)
        px_, py_ = old(100, 62)
        line([(px_-10, py_+6), (px_, py_-2), (px_+12, py_-3)], hair_light, 3, head, smooth=True)
    elif mood == 'fear':
        line([old(115,53), old(107,22), old(131,30)], hair, 5.5, head, smooth=True, edge=INK)
    elif mood == 'sleepy':
        lock(64,74, 92,40, 132,30, 170,46, 196,92, 176,70, 150,62, 112,58, 82,66)
        ox, oy = old(196, 94)
        oval(ox, oy, 9, 9, '#f3eefb', head, outline=INK)
    elif mood == 'motivated':                                 # flame-like hair and a sweatband
        lock(62,80, 72,42, 92,54, 104,26, 122,48, 140,20, 150,50, 172,38, 178,80, 152,68, 120,60, 90,70)
        line([old(63,80), old(120,69), old(178,80)], '#fff0a8', 5, head, smooth=True, edge=INK)
    elif mood == 'demotivated':                               # flat hair hanging over the forehead
        lock(59,86, 66,50, 120,40, 176,50, 183,98, 167,82, 147,91, 129,78, 109,90, 91,79, 74,95)
    elif mood == 'productive':                                # a neat side parting and a pencil behind the ear
        lock(64,80, 72,46, 108,34, 150,37, 176,58, 179,84, 160,67, 132,58, 100,62, 80,71)
        line([old(96,50), old(120,44), old(146,48)], hair_light, 3, head, smooth=True)
        line([old(160,34), old(187,70)], '#f6c64f', 5, head, edge=INK)
        line([old(185,67), old(188,72)], '#f7b0bd', 5, head)
        line([old(158.5,32), old(160,34)], INK, 3, head)
    elif mood == 'unproductive':                              # tufts sticking out every which way
        spike(66,74, 52,40, 92,64)
        spike(86,66, 94,26, 116,60)
        spike(110,62, 140,30, 136,64)
        spike(132,64, 170,34, 158,70)
        spike(150,72, 190,60, 168,86)
    else:
        lock(67,76, 91,39, 121,50, 148,38, 177,79, 144,66, 117,60, 90,71)

    # ---- face ------------------------------------------------------------------
    ink = '#373148'
    eyes, mouth = P['eyes'], P['mouth']
    lx = tw(look*3.5, 2)
    ly = P['look_y']*2.6*(1 - turn)                          # eyes look up and down too
    fx = look*4.5*(1 - turn)                                 # the face turns a little toward where it looks
    iris = mix(hair, '#ffffff', .35)
    # The near eye slides to the front of the head as it turns; the far eye slides
    # the same way, gets narrower, and goes out of sight round the side.
    far = max(0, 1 - turn*1.5)
    centres = [(index, cx + fx, cy, k) for index, (cx, cy, k) in enumerate(((tw(101, 127), 112, far), (tw(139, 148), 112, 1)))
               if k > .15]
    eye_k = [1]                                               # how wide the eye being drawn is (1 = full)
    def face(x, y):
        """Brows, cheeks and mouth: where they are from the front, or gathered at the
        front of the head (half as wide) when seen from the side."""
        return head(120 + (x-120)*tw(1, .5) + 20*turn + fx, y + ly*.5)
    def hidden(xs):
        return prof and max(xs) < 119                         # the far side of the face
    def fline(points, fill, width, **kw):
        if not hidden([x for x, _ in points]):
            line(points, fill, width, face, **kw)
    def fpoly(points, fill, **kw):
        if not hidden([x for x, _ in points]):
            poly(points, fill, face, **kw)
    def foval(cx, cy, rx, ry, fill, **kw):
        if not hidden([cx]):
            oval(cx, cy, rx, ry, fill, face, **kw)
    def farc(cx, cy, half, rise, width=3.2, colour=ink):
        fline([(cx-half, cy), (cx, cy+rise), (cx+half, cy)], colour, width, smooth=True)
    def arc(cx, cy, half, rise, width=3.2, colour=ink):
        half *= eye_k[0]
        line([(cx-half, cy), (cx, cy+rise), (cx+half, cy)], colour, width, head, smooth=True)
    def shiny(cx, cy, rx=7.5, ry=10):
        rx *= eye_k[0]
        cy += ly
        oval(cx+lx, cy, rx, ry, ink, head)
        oval(cx+lx, cy + ry*.36, rx*.66, ry*.52, iris, head)
        oval(cx+lx - rx*.3, cy - ry*.42, rx*.4, rx*.4, 'white', head)
        oval(cx+lx + rx*.38, cy + ry*.34, rx*.19, rx*.19, 'white', head)
    def wide(cx, cy, dx=0, dy=0):
        k = eye_k[0]
        oval(cx, cy - 1, 10.5*k, 12.5, 'white', head, outline=ink, width=1.8)
        oval(cx + (lx*1.4 + dx)*k, cy + dy + ly*1.3, 4*k, 5.6, ink, head)
        oval(cx + (lx*1.4 + dx - 1.2)*k, cy + dy + ly*1.3 - 2, 1.4*k, 1.4, 'white', head)

    def grin():
        pts = [(109.5, 126.5)] + quad_points([(109.5, 127), (120, 145), (130.5, 127)], 10) + [(130.5, 126.5)]
        fpoly(pts, '#7a3b4f', outline=ink, width=2)
        foval(120, 134.5, 4.6, 2.4, '#f08a9a')
    def draw_expression(name):
        """One of the EXPRESSIONS: eyes, brows, mouth and the little extras around the head."""
        spec = EXPRESSIONS[name]
        kind, brows, mouth_kind, extras = spec['eyes'], spec['brows'], spec['mouth'], spec['extras']
        if eyes == EYES_BLINK and kind in ('open', 'big', 'small', 'wide', 'up', 'down', 'side', 'tired', 'half'):
            kind = 'blink'
        brow_ink = mix(hair, INK, .4)
        red = '#e0475f'
        for index, cx, cy, eye_k[0] in centres:
            k = eye_k[0]
            if kind == 'open':
                shiny(cx, cy)
            elif kind == 'big':
                shiny(cx, cy - 1, 9, 12)
            elif kind == 'small':
                shiny(cx, cy + 2, 5.4, 7.4)
            elif kind == 'wide':
                wide(cx, cy)
            elif kind == 'up':                                # looking up and away, a little dreamy
                shiny(cx + 1.5*k, cy - 3, 7.5, 10)
            elif kind == 'down':                              # looking down and to the side
                shiny(cx + 2.5*k, cy + 3, 6.5, 8.5)
            elif kind == 'side':                              # a sideways look
                shiny(cx + 4*k, cy + 1, 6.5, 8.5)
                w = 9*k
                poly([(cx-w, cy-12), (cx+w, cy-12), (cx+w, cy-3), (cx-w, cy-3)], color, head)
                line([(cx-w+.5, cy-3), (cx+w-.5, cy-3.5)], ink, 2.6, head)
            elif kind in ('tired', 'half'):                   # heavy eyelids
                shiny(cx, cy + (2 if kind == 'tired' else 1), 7, 9)
                w = 9.5*k
                lid = cy + (1.5 if kind == 'tired' else -1.5)
                poly([(cx-w, cy-13), (cx+w, cy-13), (cx+w, lid), (cx-w, lid)], color, head)
                line([(cx-w+.5, lid), (cx+w-.5, lid)], ink, 2.6, head)
            elif kind == 'happy' or (kind == 'wink' and index == 1):
                arc(cx, cy + 3, 8.5, -9, 3.4)
            elif kind == 'wink':
                shiny(cx, cy)
            elif kind == 'closed':                            # calm, closed eyes
                arc(cx, cy + 1, 8.5, 5, 3)
                for dx in (-6, 0, 6):                         # lashes
                    line([(cx + dx*k*.9, cy + 4.6 - abs(dx)*.25), (cx + dx*k*1.1, cy + 8 - abs(dx)*.2)], ink, 1.6, head)
            elif kind == 'blink':
                arc(cx, cy + 1, 8, 4)
            elif kind == 'squint':                            # squeezed shut: > <
                d = 1 if index == 0 else -1
                line([(cx - 7*d*k, cy - 6), (cx + 6*d*k, cy), (cx - 7*d*k, cy + 6)], ink, 3.2, head)
            elif kind == 'heart':
                hx, hy, r = cx, cy, 8.5*k
                heart = [(hx + r*16*math.sin(a)**3/16, hy - r*(13*math.cos(a) - 5*math.cos(2*a) - 2*math.cos(3*a)
                          - math.cos(4*a))/16) for a in [i*2*math.pi/36 for i in range(36)]]
                poly(heart, red, head, outline=ink, width=1.6)
                oval(hx - 3*k, hy - 3, 1.8*k, 1.8, '#ffd3dc', head)
            elif kind == 'star':
                r = 10*k
                star = [(cx + (r if j % 2 == 0 else r*.45)*math.cos(-math.pi/2 + j*math.pi/5),
                         cy + (r if j % 2 == 0 else r*.45)*math.sin(-math.pi/2 + j*math.pi/5)) for j in range(10)]
                poly(star, '#ffd65c', head, outline=ink, width=1.8)
        # brows
        if brows == 'angry':
            fline([(87, 95), (111, 104)], brow_ink, 4.2)
            fline([(129, 104), (153, 95)], brow_ink, 4.2)
        elif brows == 'determined':
            fline([(88, 96), (110, 101)], brow_ink, 4)
            fline([(130, 101), (152, 96)], brow_ink, 4)
        elif brows == 'sad':
            fline([(88, 99), (108, 94)], brow_ink, 3)
            fline([(132, 94), (152, 99)], brow_ink, 3)
        elif brows == 'worried':
            fline([(89, 96), (99, 92), (109, 89)], brow_ink, 2.8, smooth=True)
            fline([(131, 89), (141, 92), (151, 96)], brow_ink, 2.8, smooth=True)
        elif brows == 'raised':
            fline([(89, 92), (99, 86), (110, 89)], brow_ink, 2.8, smooth=True)
            fline([(130, 89), (141, 86), (151, 92)], brow_ink, 2.8, smooth=True)
        elif brows == 'one_up':
            fline([(89, 98), (109, 97)], brow_ink, 2.8)
            fline([(130, 90), (141, 84), (152, 89)], brow_ink, 2.8, smooth=True)
        elif brows == 'flat':
            fline([(89, 97), (109, 97)], brow_ink, 2.8)
            fline([(131, 97), (151, 97)], brow_ink, 2.8)
        # cheeks
        if 'big_blush' in extras:
            for cx in (86, 154):
                foval(cx, 124, 10, 5.5, mix(blush, '#ff4f6d', .35))
                for dx in (-5, 0, 5):
                    fline([(cx + dx - 1.5, 127), (cx + dx + 1.5, 121)], '#c23a55', 1.5)
        elif 'blush' in extras:
            foval(86, 124, 7.5, 4, blush)
            foval(154, 124, 7.5, 4, blush)
        # mouth
        if mouth_kind == 'grin':
            grin()
        elif mouth_kind == 'smile':
            farc(120, 127.5, 8.5, 7, 2.8)
        elif mouth_kind == 'small':
            farc(120, 128.5, 5.5, 4, 2.6)
        elif mouth_kind == 'frown':
            farc(120, 134, 8, -6.5, 2.8)
        elif mouth_kind == 'oh':
            foval(120, 132, 4, 4.6, '#7d5261', outline=ink, width=1.6)
        elif mouth_kind == 'O':
            foval(120, 133, 6.5, 8, '#7a3b4f', outline=ink, width=2)
            foval(120, 137, 3.6, 2.4, '#f08a9a')
        elif mouth_kind == 'wavy':
            fline([(110, 131), (115, 128), (120, 132), (125, 128), (130, 131)], ink, 2.6)
        elif mouth_kind == 'flat':
            fline([(112, 131), (128, 131)], ink, 2.8)
        elif mouth_kind == 'set':                             # pressed lips, a little down at the ends
            fline([(110, 132), (114, 130), (126, 130), (130, 132)], ink, 3)
        elif mouth_kind == 'smirk':
            fline([(111, 130), (122, 131), (130, 125)], ink, 2.8, smooth=True)
        elif mouth_kind == 'teeth':                           # clenched teeth
            fpoly([(108, 127), (132, 127), (130, 136), (110, 136)], 'white', outline=ink, width=2)
            fline([(109, 131.5), (131, 131.5)], ink, 1.4)
            for x in (114, 120, 126):
                fline([(x, 127.5), (x, 135.5)], ink, 1.2)
        elif mouth_kind == 'laugh':                           # wide open, tongue showing
            pts = [(106, 125)] + quad_points([(106, 125.5), (120, 152), (134, 125.5)], 12) + [(134, 125)]
            fpoly(pts, '#7a3b4f', outline=ink, width=2)
            foval(120, 139, 7, 4.2, '#f08a9a')
            fline([(108, 126.5), (132, 126.5)], 'white', 2.4)
        elif mouth_kind == 'cry':                             # a wobbly, open cry
            foval(120, 134, 8, 6.5, '#7a3b4f', outline=ink, width=2)
            fline([(113, 130), (120, 132.5), (127, 130)], '#f08a9a', 2)
        elif mouth_kind == 'tongue':
            farc(120, 127.5, 8.5, 6, 2.8)
            fpoly(quad_points([(115, 131), (119, 142), (125, 131)], 8), '#f08a9a', outline=ink, width=1.6)
            fline([(120, 132), (120, 137)], '#d46a7e', 1.2)
        elif mouth_kind == 'pout':
            foval(122, 131, 4, 3.2, '#c86a7c', outline=ink, width=1.6)
            fline([(127, 128), (130, 126)], ink, 1.8)
        elif mouth_kind == 'yuck':                            # wavy, pulled down, tongue out
            fline([(109, 129), (114, 132), (120, 129), (126, 132), (131, 129)], '#3e6651', 3)
            fpoly(quad_points([(116, 131), (119, 139), (123, 131)], 6), '#9ccf8a', outline=ink, width=1.4)
        elif mouth_kind == 'yawn':
            foval(120, 132, 6, 7.5, '#6b4f66', outline=ink, width=1.6)
        # little drawings around the head (they stay upright and only show from the front)
        if turn > .55:
            return
        def mark(points, colour, width=2.4):
            line(points, colour, width, head)
        if 'tear' in extras and len(centres) == 2:
            fpoly([(98, 122), (101.5, 130), (98, 133), (94.5, 130)], '#a9dcf4', outline=ink, width=1.4)
        if 'tears' in extras:                                 # streams down both cheeks
            for cx in (97, 143):
                fpoly([(cx-3, 118), (cx+3, 118), (cx+4.5, 140), (cx, 146), (cx-4.5, 140)], '#a9dcf4', outline=ink, width=1.4)
        if 'joy_tears' in extras:
            for cx, d in ((84, -1), (156, 1)):
                fpoly([(cx, 108), (cx + 5*d, 104), (cx + 9*d, 110), (cx + 4*d, 113)], '#a9dcf4', outline=ink, width=1.3)
        if 'sweat' in extras:
            fpoly([(162, 80), (167.5, 91), (162, 95.5), (156.5, 91)], '#bfe3f5', outline=ink, width=1.4)
        if 'vein' in extras:                                  # the little cross mark of annoyance
            for pts in ([(148, 68), (153, 73), (148, 78)], [(162, 68), (157, 73), (162, 78)]):
                mark(pts, '#d4404e', 2.8)
        if 'gloom' in extras:                                 # dark lines over the forehead
            for x in (96, 106, 116, 126, 136, 146):
                fline([(x, 72 + (x % 20)/4), (x, 86)], mix(hair, '#5a4b8a', .5), 2)
        if 'pop' in extras:                                   # surprise lines
            for a in (-60, -90, -120):
                r1, r2 = 56, 68
                ax, ay = math.cos(math.radians(a)), math.sin(math.radians(a))
                mark([(120 + r1*ax, 92 + r1*ay), (120 + r2*ax, 92 + r2*ay)], INK, 2.6)
        if 'question' in extras:
            qx, qy = 178, 46
            mark(quad_points([(qx - 6, qy), (qx, qy - 9), (qx + 6, qy)], 8) + [(qx + 5, qy + 4), (qx, qy + 7), (qx, qy + 12)], '#6c4fa0', 3.2)
            oval(qx, qy + 18, 2.2, 2.2, '#6c4fa0', head)
        if 'dots' in extras:                                  # thought bubbles
            n = (P['zz'] % 4) + 1
            for i, (x, y, r) in enumerate([(160, 80, 3), (170, 66, 4.5), (184, 48, 7)]):
                if i < n:
                    oval(x, y, r, r, '#f4effa', head, outline=INK, width=1.5)
        if 'zz' in extras:
            for k, (x, y, sz) in enumerate([(164, 74, 7), (176, 56, 9), (190, 36, 11)]):
                if k <= P['zz'] % 4 and P['zz'] % 4 < 3:
                    mark([(x, y), (x+sz, y), (x, y+sz), (x+sz, y+sz)], '#7c74b8', 2.5)
        if 'ha' in extras:                                    # laughing lines beside the head
            for d in (-1, 1):
                for dy in (-6, 6):
                    mark([(120 + d*58, 100 + dy), (120 + d*66, 97 + dy*1.4)], INK, 2.4)
        if 'fire' in extras:                                  # a small flame of resolve
            fx_, fy_ = 170, 62
            flame = [(fx_, fy_ - 16), (fx_ + 8, fy_ - 2), (fx_ + 5, fy_ + 6), (fx_ - 5, fy_ + 6), (fx_ - 8, fy_ - 2)]
            poly(flame, '#ff8a3d', head, outline=INK, width=1.5)
            poly([(fx_, fy_ - 6), (fx_ + 4, fy_ + 2), (fx_ - 4, fy_ + 2)], '#ffd65c', head)

    if P['face']:
        draw_expression(P['face'])
    else:
        if mood == 'sleepy' and eyes not in (EYES_HAPPY, EYES_WINK):
            for index, cx, cy, eye_k[0] in centres:
                arc(cx, cy - 1, 9, 5)
        else:
            for index, cx, cy, eye_k[0] in centres:
                if eyes == EYES_BLINK:
                    arc(cx, cy + 1, 8, 4)
                elif eyes == EYES_HAPPY or (eyes == EYES_WINK and index == 1):
                    arc(cx, cy + 3, 8.5, -9, 3.4)
                elif mood in ('anxiety', 'fear'):
                    wide(cx, cy)
                elif mood == 'unproductive':                      # eyes wandering in different directions
                    wide(cx, cy, *((-3, -4) if index == 0 else (3, 3)))
                elif mood == 'sadness':
                    shiny(cx, cy + 1, 5.6, 7.6)
                else:
                    shiny(cx, cy)
                    if mood in ('disgust', 'demotivated'):        # heavy eyelids
                        w = 9.5*eye_k[0]
                        poly([(cx+lx-w, cy-12), (cx+lx+w, cy-12), (cx+lx+w, cy-2.5), (cx+lx-w, cy-2.5)], color, head)
                        line([(cx+lx-w+.5, cy-2.5), (cx+lx+w-.5, cy-2.5)], ink, 2.4, head)
        open_eyes = eyes in (EYES_OPEN, EYES_BLINK)
        if mood == 'sadness':                                     # round glasses
            frame = '#4d5270'
            for index, cx, cy, k in centres:
                pts = ellipse_points(cx, cy + 1, 15.5*k, 15)
                ops.append(('line', final([head(*p) for p in pts + pts[:2]]), frame, 2.6*zoom))
            if len(centres) == 2:                                 # the bridge between the two lenses
                line([(centres[0][1] + 15.5*centres[0][3], 111), (centres[1][1] - 15.5, 111)], frame, 2.4, head)
            if turn > .3:                                         # the arm of the glasses comes into view
                line([(centres[-1][1] - 15.5, 111), (tw(120, 106), 107)], frame, 2.4, head)
            if open_eyes:
                fline([(88, 93), (106, 89)], frame, 2.6)
                fline([(134, 89), (152, 93)], frame, 2.6)
        elif mood == 'anger':
            fline([(87, 97), (111, 105)], '#733541', 4.6)
            fline([(129, 105), (153, 97)], '#733541', 4.6)
        elif mood in ('anxiety', 'fear') and open_eyes:
            brow = mix(hair, INK, .35)
            fline([(89, 95), (107, 92)], brow, 2.8)
            fline([(133, 92), (151, 95)], brow, 2.8)
            if mood == 'anxiety':                                 # a little sweat drop
                fpoly([(163, 84), (167.5, 93), (163, 97), (158.5, 93)], '#bfe3f5', outline=ink, width=1.4)
        elif mood == 'disgust' and open_eyes:
            brow = mix(hair, INK, .35)
            fline([(90, 100), (110, 98)], brow, 2.8)
            fline([(131, 92), (151, 97)], brow, 2.8)
        elif mood == 'motivated' and open_eyes:                   # set, determined brows
            brow = mix(hair, INK, .4)
            fline([(88, 96), (110, 100)], brow, 3.4)
            fline([(130, 100), (152, 96)], brow, 3.4)
        elif mood == 'demotivated' and open_eyes:
            brow = mix(hair, INK, .3)
            fline([(87, 102), (108, 96)], brow, 2.8)
            fline([(132, 96), (153, 102)], brow, 2.8)
        elif mood == 'productive' and open_eyes:
            brow = mix(hair, INK, .3)
            fline([(91, 97), (109, 96)], brow, 2.6)
            fline([(131, 96), (149, 97)], brow, 2.6)
        elif mood == 'unproductive' and open_eyes:
            brow = mix(hair, INK, .3)
            fline([(89, 93), (107, 96)], brow, 2.8)
            fline([(133, 90), (151, 92)], brow, 2.8)
        if mood in ('joy', 'calm', 'sleepy', 'motivated', 'productive') or eyes in (EYES_HAPPY, EYES_WINK):
            foval(86, 124, 7.5, 4, blush)
            foval(154, 124, 7.5, 4, blush)

        if P['yawn'] > .05 or (mood == 'sleepy' and mouth == MOUTH_MOOD and eyes not in (EYES_HAPPY, EYES_WINK)):
            g = 1 + P['yawn']*1.3
            foval(120, 131, 4.6*g, 5.2*g, '#6b4f66', outline=ink, width=1.6)
        elif mouth == MOUTH_GRIN or (mood in ('joy', 'motivated') and mouth == MOUTH_MOOD):
            grin()
        elif mouth == MOUTH_OH:
            foval(120, 131, 4.5, 5.5, '#7d5261', outline=ink, width=1.6)
        elif eyes in (EYES_HAPPY, EYES_WINK):
            farc(120, 127.5, 8.5, 7, 2.8)
        elif mood == 'sadness':
            farc(120, 133.5, 8, -6.5, 2.8)
        elif mood == 'anger':
            farc(120, 134.5, 10, -7, 3, '#733541')
        elif mood in ('anxiety', 'unproductive'):
            fline([(110, 131), (115, 128), (120, 132), (125, 128), (130, 131)], ink, 2.6)
        elif mood == 'demotivated':
            fline([(111, 132), (129, 133)], ink, 2.8)
        elif mood == 'fear':
            foval(120, 131, 4.5, 5.5, '#7d5261', outline=ink, width=1.6)
        elif mood == 'disgust':
            fline([(111, 133), (129, 128)], '#3e6651', 3)
        else:
            farc(120, 127.5, 8.5, 7, 2.8)

    if P['zz'] >= 0 and lie > .5:                             # asleep on the ground: z's rise from the head
        for k, (x, y, s) in enumerate([(92,104,7),(80,84,9),(66,60,11)]):
            if k <= P['zz'] % 4 and P['zz'] % 4 < 3:
                ops.append(('line', final([(x,y), (x+s,y), (x,y+s), (x+s,y+s)], upright=True), '#7c74b8', 2.5))
    elif P['zz'] >= 0 and mood == 'sleepy':                   # z's float up in turn
        for k, (x, y, s) in enumerate([(176,46,7),(190,30,9),(206,12,11)]):
            if k <= P['zz'] % 4 and P['zz'] % 4 < 3:
                x, y = old(x, y)
                line([(x,y), (x+s,y), (x,y+s), (x+s,y+s)], '#7c74b8', 2.5, head)

    # Raised arms last, so a wave shows in front of the head.
    for in_front, draw in arms:
        if in_front:
            draw()

    if cloud > .02:                                           # the front of the cloud, so MOODI sinks in a little
        front = [(-70, 12, 20), (-38, 14, 24), (-2, 15, 25), (34, 14, 24), (66, 12, 20)]
        puffs(front, INK, 2.2)
        puffs(front, '#ffffff')
        puffs([(-40, 19, 17), (0, 20, 19), (38, 19, 16)], '#e8eef8')
    if P['spark']:                                            # little stars while dancing
        spots = [(50, 78, 7), (192, 96, 6), (182, 46, 8), (58, 150, 5), (66, 40, 6), (196, 150, 5)]
        for index, (x, y, r) in enumerate(spots):
            if (index + P['spark']) % 3 == 0:
                if P['face'] == 'in_love':                   # little hearts instead of stars
                    r *= .9
                    shape = [(x + r*16*math.sin(a)**3/16, y - jump*.4 - r*(13*math.cos(a) - 5*math.cos(2*a)
                              - 2*math.cos(3*a) - math.cos(4*a))/16) for a in [i*2*math.pi/28 for i in range(28)]]
                    poly(shape, '#ff6f8e', plain, outline=INK, width=1.3)
                    continue
                star = []
                for k in range(8):
                    radius = r if k % 2 == 0 else r*.36
                    star.append((x + radius*math.cos(k*math.pi/4), y - jump*.4 + radius*math.sin(k*math.pi/4)))
                poly(star, '#ffd65c', plain, outline=INK, width=1.3)
    if halo:
        for x, y in [(38,61),(194,89),(186,38)]:
            ops.append(('line', [(x-4,y),(x+4,y)], '#b9a3d0', 2))
            ops.append(('line', [(x,y-4),(x,y+4)], '#b9a3d0', 2))
    return ops


class Character(tk.Canvas):
    def __init__(self, parent, mood='joy', size=210, halo=True, shadow=True, render='canvas', view=None, **kwargs):
        kwargs.setdefault('borderwidth', 0)
        kwargs.setdefault('relief', 'flat')
        super().__init__(parent, width=size, height=size, highlightthickness=0, **kwargs)
        self.size = size
        self.halo = halo
        self.shadow = shadow
        self.view = view or ('portrait' if halo else 'stage')
        self.render = 'image' if render == 'image' and pillow_available() else 'canvas'
        self.on_mood_change = None
        self.on_frame = None
        self.walking = False
        self.running = False
        self.direction = 1
        self.mood = mood
        self.phase = 0.0            # walk cycle position (radians)
        self.started = time.monotonic()
        self.action = None          # (name, started, duration_s)
        self._action_timer = None
        self.resting = False        # resting between actions (see rest_kind)
        self.rest_kind = 'lie'      # 'lie' (on the ground), 'cloud' (on a floating cloud) or 'meditate'
        self.expression = None      # (face name, shown since, shown until): see EXPRESSIONS
        self.gaze = None            # (x, y) from -1 to 1: where the eyes look, e.g. at the mouse pointer
        self.frame_key = None
        self.mask_rects = None
        self.ops = []
        self._cache = OrderedDict()
        self._image_item = None
        self._photo = None
        self.frame_pixels = None    # the current frame as raw blue-green-red bytes
        self._timer = None
        self.draw()
        self._animate()
        self.bind('<Destroy>', self._destroyed, add='+')

    # ---- public control -----------------------------------------------------
    def _destroyed(self, event):
        if event.widget is self:
            for name in ('_timer', '_action_timer'):
                if getattr(self, name):
                    self.after_cancel(getattr(self, name)); setattr(self, name, None)

    def set_mood(self, mood):
        self.mood = mood
        self.draw()
        if self.on_mood_change:
            self.on_mood_change()

    def set_walking(self, walking, direction=1, run=False):
        if walking:
            self.resting = False
        self.walking = walking
        self.running = bool(walking and run)
        self.direction = direction
        if walking:
            self.cancel_action()
        self._restart()
        if self.on_mood_change:
            self.on_mood_change()

    def advance(self, pixels):
        """Move the walk cycle forward by the distance the window just travelled."""
        stride = self.size * .24 / STYLE[self.mood]['cadence']   # pixels per step
        if self.running:
            stride *= 1.7
        self.phase += abs(pixels) / stride * math.pi

    def walk_speed(self):
        return STYLE[self.mood]['speed']

    def play(self, name, on_done=None, duration_ms=None):
        """Run a short action (see ACTION_MS), then call on_done."""
        self.cancel_action()
        duration = (duration_ms if duration_ms is not None else ACTION_MS[name]) / 1000
        self.action = (name, time.monotonic(), duration)
        self.walking = self.running = False
        self._restart()
        def finished():
            self._action_timer = None
            self.action = None
            self.draw()
            if on_done:
                on_done()
        self._action_timer = self.after(int(duration*1000), finished)

    def lie_down(self, on_done=None, kind='lie'):
        """Rest until wake_up() is called: lie on the ground ('lie'), nap on a floating
        cloud ('cloud') or sit cross-legged and meditate ('meditate')."""
        self.expression = None
        self.rest_kind = kind
        def asleep():
            self.resting = True
            if on_done:
                on_done()
        self.play(REST_ACTIONS[kind][0], asleep)

    def lying(self):
        """Resting, or on the way into a rest."""
        starts = {start for start, _ in REST_ACTIONS.values()}
        return self.resting or bool(self.action and self.action[0] in starts)

    def wake_up(self, on_done=None):
        if not self.lying():
            if on_done:
                on_done()
            return
        self.cancel_action()                   # also stops a rest that has not settled yet
        self.resting = False
        self.play(REST_ACTIONS[self.rest_kind][1], on_done)

    def show_face(self, name, seconds=4.0):
        """Show one of the EXPRESSIONS for a few seconds (None clears it)."""
        if name is None:
            self.expression = None
        else:
            if name not in EXPRESSIONS:
                raise ValueError(f'Unknown face: {name}')
            now = time.monotonic()
            self.expression = (name, now, now + seconds)
        self.draw()

    def current_face(self):
        if self.expression and time.monotonic() < self.expression[2]:
            return self.expression[0]
        return None

    def cancel_action(self):
        if self._action_timer:
            self.after_cancel(self._action_timer)
            self._action_timer = None
        self.action = None

    def stop_animation(self):
        self.cancel_action()
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None

    def _restart(self):
        if self._timer:
            self.after_cancel(self._timer)
        self._animate()

    def _animate(self):
        self.draw()
        busy = self.walking or self.action or self.current_face()
        self._timer = self.after(33 if busy else int(IDLE_LOOP*1000/IDLE_STEPS), self._animate)

    # ---- pose -------------------------------------------------------------
    def pose(self):
        """All animation values for this instant, rounded so frames repeat and cache."""
        P = rest_pose(self.mood, self.direction)
        now = time.monotonic()
        if self.walking:
            step = round(self.phase / (2*math.pi) * WALK_STEPS) % WALK_STEPS
            walk_pose(P, step, self.running)
        else:
            loop_t = (now - self.started) % (IDLE_LOOP*3)
            i = int(loop_t / IDLE_LOOP * IDLE_STEPS)
            breath = math.sin(i % IDLE_STEPS / IDLE_STEPS * 4*math.pi)
            if self.resting and self.rest_kind == 'meditate':
                # Sitting still on the mat, breathing slowly, now and then a small sparkle.
                P.update(sit=1, face='meditate', sy=1 + .03*breath, sx=1 - .015*breath, h1=(-7.8, 9), h2=(7.8, 9),
                         nod=1.5*breath, spark=(1 + (i // 16) % 3) if (i // 16) % 4 == 0 else 0)
            elif self.resting and self.rest_kind == 'cloud':
                # Asleep on a cloud that floats up and down a little.
                P.update(lie=1, profile=1, cloud=1, float=CLOUD_FLOAT + 4*math.sin(i % IDLE_STEPS / IDLE_STEPS * 2*math.pi),
                         face='asleep', sy=1 + .025*breath, sx=1 - .015*breath, zz=(i // 9) % 4,
                         h1=BELLY_HANDS[0], h2=BELLY_HANDS[1])
            elif self.resting:
                # Asleep on its back on the ground: slow breathing and z's.
                P.update(lie=1, profile=1, face='asleep', sy=1 + .025*breath, sx=1 - .015*breath, zz=(i // 9) % 4,
                         h1=BELLY_HANDS[0], h2=BELLY_HANDS[1])
            else:
                idle_pose(P, i)
                face = self.current_face()
                if face:
                    expression_pose(P, face, now - self.expression[1])
                elif self.gaze is not None:
                    P['look'], P['look_y'] = self.gaze
                    P['nod'] += 3*self.gaze[1]               # the head follows the eyes a little
        if self.action:
            name, began, duration = self.action
            u = min(1, (now - began) / duration) if duration else 1
            u = round(u*duration*30) / max(1, round(duration*30))   # 30 frames per second
            action_pose(P, name, u)
        if self.direction < 0:
            P['look'] = -P['look']
        return freeze(P)

    def build(self, pose):
        return build_ops(pose, self.halo, self.shadow, self.view)

    # ---- renderers ----------------------------------------------------------
    def _draw_canvas(self, ops):
        self.delete('all')
        scale = self.size / 240
        for op in ops:
            if op[0] == 'line':
                _, points, fill, width = op
                self.create_line(*[v*scale for p in points for v in p], fill=fill,
                                 width=width*scale, capstyle='round', joinstyle='round')
            else:
                _, points, fill, tag, outline, width = op
                self.create_polygon(*[v*scale for p in points for v in p], fill=fill,
                                    outline=outline or '', width=width*scale if outline else 0,
                                    joinstyle='round', tags=(tag,) if tag else ())

    def _render_image(self, ops):
        small = render_ops(ops, self.size)
        # Every pixel is either fully shown or fully hidden. The window outline
        # is cut from this same alpha, so picture and outline always match.
        alpha = small.getchannel('A').point(lambda a: 255 if a >= 128 else 0)
        small.putalpha(alpha)
        # Kept as raw bytes in the order an X11 screen stores them (blue, green,
        # red), ready to be painted straight into the window.
        return opaque_rectangles(alpha), small.tobytes('raw', 'BGRA')

    def draw(self):
        pose = self.pose()
        if pose == self.frame_key and (self.render == 'image' or self.find_all()):
            return                                    # nothing visible changed
        self.frame_key = pose
        self.ops = self.build(pose)
        if self.render == 'canvas':
            self._draw_canvas(self.ops)
            self.mask_rects = None
        else:
            key = (pose, self.halo, self.shadow, self.view)
            frame = self._cache.get(key)
            if frame is None:
                frame = self._cache[key] = self._render_image(self.ops)
                while len(self._cache) > CACHE_LIMIT:
                    self._cache.popitem(last=False)
            else:
                self._cache.move_to_end(key)
            from PIL import Image, ImageTk
            self.mask_rects, self.frame_pixels = frame
            picture = Image.frombuffer('RGBA', (self.size, self.size), self.frame_pixels, 'raw', 'BGRA', 0, 1)
            if self._photo is None or self._image_item is None or not self.find_all():
                self.delete('all')
                self._photo = ImageTk.PhotoImage(picture, master=self)
                self._image_item = self.create_image(0, 0, image=self._photo, anchor='nw')
            else:
                self._photo.paste(picture)          # one picture, repainted for each frame
        if self.on_frame:
            self.on_frame()

    def has_shadow(self):
        return any(op[0] == 'poly' and op[3] == 'shadow' for op in self.ops)


def render_ops(ops, size):
    """Draw a list of character shapes into a smooth RGBA Pillow image."""
    from PIL import Image, ImageDraw
    big = size * SUPERSAMPLE
    scale = big / 240
    image = Image.new('RGBA', (big, big), (0,0,0,0))
    draw = ImageDraw.Draw(image)
    def stroke(points, fill, width):
        w = max(1, round(width*scale))
        pts = [(x*scale, y*scale) for x, y in points]
        draw.line(pts, fill=fill, width=w, joint='curve')
        for x, y in (pts[0], pts[-1]):          # round line ends
            draw.ellipse((x-w/2, y-w/2, x+w/2, y+w/2), fill=fill)
    for op in ops:
        if op[0] == 'line':
            stroke(op[1], op[2], op[3])
        else:
            _, points, fill, _tag, outline, width = op
            draw.polygon([(x*scale, y*scale) for x, y in points], fill=fill)
            if outline:
                stroke(list(points) + list(points[:2]), outline, width)
    return image.resize((size, size), getattr(Image, 'Resampling', Image).LANCZOS)


def character_image(mood, size, shadow=True, direction=1, view='portrait', feet_dy=0, blink=False, **pose):
    """One still pose of a MOODI character as a Pillow image (no Tk needed).

    Pose values are the POSE_KEYS (bob, tilt, sx, sy, jump, f1, f2, h1, h2, nod,
    look, eyes, mouth, yawn, zz, jitter, droop, spark)."""
    P = rest_pose(mood, direction)
    unknown = set(pose) - set(P)
    if unknown:
        raise TypeError(f'Unknown pose values: {sorted(unknown)}')
    P.update(pose)
    if feet_dy:
        P['jump'] = -feet_dy
    if blink:
        P['eyes'] = EYES_BLINK
    return render_ops(build_ops(freeze(P), False, shadow, view), size)


def action_frames(mood, name, size, count, shadow=True, view='stage'):
    """Evenly spaced stills of one action, for previews and tests."""
    frames = []
    for i in range(count):
        P = idle_pose(rest_pose(mood), 0)
        action_pose(P, name, i/(count-1) if count > 1 else 0)
        frames.append(render_ops(build_ops(freeze(P), False, shadow, view), size))
    return frames
