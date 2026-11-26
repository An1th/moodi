# MOODI 0.11.0

## A redrawn cast

The eight feelings keep their colours, hair and personalities, and are drawn
again as small chibi figures: a big head with shiny eyes, a round body, bendy
arms with hands, short legs with shoes, soft shading and an ink outline. The
same drawing is used on the desktop, in the check-in form and in the comic.

## New moves

- Run: a faster gait with a forward lean and pumping arms.
- Jump: a wind-up, a leap with arms up and knees tucked, and a soft landing.
- Dance: twelve beats. Side to side with one arm up at a time, both arms up
  with little hops, a twirl, and a finishing pose with a wink.
- Hearts: hands to the heart, arms thrown open, and five or six hearts float
  up from the character and fade.

Each feeling does these in its own way. Joy goes big, Sadness and Sleepy keep
it small and gentle.

## When you see them

- Between check-ins: every 20 to 30 minutes MOODI runs in from the left,
  performs a short routine (about ten seconds) and runs off. It asks nothing.
  Switch this off with "Drop by to play between check-ins" in the right-click
  menu. Pausing prompts stops it too, and a check-in that is due comes first.
- Double-click the character: a jump and hearts. A single click still opens
  or closes the speech bubble.
- Right-click, Play: Dance, Jump, Send hearts, or The whole show.
- After you save a check-in: hands to the heart and a few hearts as a
  thank-you, then the usual goodbye.

## Fixed: flicker and dark flashes

The character's window is cut to the outline of each frame. Until now the
outline and the picture were changed in separate steps by two connections to
the display, a few milliseconds apart. Whenever the desktop redrew the screen
in between, it showed the window's dark background where the character was
about to be or had just been. In a test that samples the screen during
animation, the old version showed this in 27 of about 1,100 samples.

Now each frame is sent as one step: the display is held for a moment, the
outline is changed, the picture is painted straight into the window, and the
display is released. Nothing else can see a half-finished frame. The window
also no longer has a background colour for the display to fill in. The same
sampling test shows 0 flashes in about 900 samples. On unusual screens (not
24-bit colour) MOODI falls back to the earlier method.

Hearts float in their own small windows whose outline never changes, so they
cannot flicker either.

## Notes

- The companion window is a little larger, so there is room to jump and
  dance. The character itself is about the same size on screen as before.
- Frames are drawn faster (about 6 ms each) and the outline is computed about
  ten times faster, so new moves do not stutter the first time they play.
- Hearts need Pillow, like the character's see-through window.
- Tested on Linux with 44 unit tests and 6 desktop smoke tests, including a
  timed visit and a pixel-for-pixel check of the painted frame. Windows has
  not been tested.
