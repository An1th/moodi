# MOODI 0.6.0

## The square box around the character is gone

Earlier builds clipped the wrong X window. Tk puts every toplevel inside an
extra "wrapper" window, and on newer Tk (9.x) `wm frame` hands back the inner
window instead of that wrapper. The character itself was clipped, but the
wrapper around it stayed square, so a box showed up behind the character
(often filled with leftover pixels from earlier frames).

0.6.0 walks up the real X window tree and clips every level, including the
wrapper. Clicks next to the character now pass through to whatever is behind it.

Other changes:

- The character walks in from the left edge, along the bottom of the screen,
  stops near the bottom-left corner, and walks back out to the left.
- A ground shadow is drawn under the feet. It stays on the ground and shrinks
  a little on each step.
- The see-through outline is one pixel tighter, so no pale rim shows.
- X11 libraries are found even when `find_library` returns nothing (seen with
  some conda and venv Pythons).
- On start, the terminal prints the version, Python/Tk versions and the
  transparency mode, for example
  `MOODI 0.6.0 started · Python 3.14.7 · Tk 9.0 · character transparency: x11 shaped`.

Checked with screenshots taken over a striped test desktop on X11 (Tk 9.0),
plus the existing unit and GUI smoke tests.
