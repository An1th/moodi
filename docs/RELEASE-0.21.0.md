# MOODI 0.21.0

## MOODI stays on screen

MOODI no longer walks away after each check-in. It walks in once, when it
starts, and then stays near the bottom-left corner of the screen.

- Its eyes and face follow the mouse pointer: left, right, up and down.
- When the pointer comes back near MOODI after being away, it waves.
- Every minute or so it does something by itself: lies down for a nap (25 to
  60 seconds, with z's), waves, hops or stretches.
- A nap ends when the pointer comes close, when you click MOODI, or when
  something needs it (a check-in, kind words, the Play menu).
- Kind words every 20 minutes now appear where MOODI stands.
- "Walk away for 10 minutes" in the right-click menu still sends it off for
  ten minutes.
- "Stay on screen" in the right-click menu switches this off. MOODI then
  works as before: it walks in for each visit and leaves afterwards. The
  choice is remembered.

## Minimise the pop-up

The check-in pop-up (and the other pop-ups) have a "–" button next to "×".
It tucks the pop-up away and shows a small speech icon above MOODI. Click
the icon, or MOODI, to bring the pop-up back exactly as you left it, with
your chosen feeling, pressure and any words you had typed. While a check-in
is minimised, MOODI does not ask again. The icon moves with MOODI when you
drag it.

## Notes

- On Linux desktops that run Wayland, MOODI can only see the pointer while
  it is over a window that uses X11 (MOODI's own windows among them), so
  the eyes may stop following when the pointer is elsewhere. On X11 and on
  Windows they follow everywhere.
- Your journal is not changed by this update.

Tested on Linux with 74 unit tests and 12 desktop smoke tests, including a
run with the Windows layout of the pop-up. Not tested on a Windows computer.
