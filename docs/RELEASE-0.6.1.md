# MOODI 0.6.1

## Smoother character (no more glitching)

In 0.6.0 every animation frame (20 per second while walking) deleted and
redrew about 30 canvas shapes, then rebuilt the see-through outline by
redrawing those shapes again with Pillow. The two drawings never matched
exactly, and the outline was sometimes applied before the new picture was on
screen, so edges flickered and parts of the character jumped.

Now the companion draws each pose once with Pillow into a single picture,
takes the see-through outline from that same picture's pixels, and caches both.
Each frame paints the picture first and then applies the outline. Poses repeat,
so after the first walk cycle almost nothing is redrawn. A frame now takes
about 6 ms instead of rebuilding everything, and the window outline matches the
drawn pixels exactly (checked in `tests/smoke_transparency_gui.py`).

The colour behind the character is now a dark ink tone, so if a compositor ever
shows an edge pixel a frame early it looks like outline, not a pale flash.

## New feeling: Sleepy

- Added to the speech bubble, the full check-in form, the journal, daily
  summaries and the share card's mood mix.
- New Sleepy character: periwinkle body, droopy nightcap with a pompom, closed
  eyes, a small yawn and z's that float up in turn.
