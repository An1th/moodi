# MOODI 0.7.0

## Livelier animation

Walking
- Eases in and out instead of sliding at a constant speed.
- The walk cycle follows the distance travelled, so the feet never slide.
- Feet lift and plant, hands swing opposite the feet, and the body bobs,
  leans, sways and squashes a little on each footfall.
- The window moves 60 times a second; the character draws at 30 frames a second.

Arrival and goodbye
- After the last step the character settles, then waves hello while the
  speech bubble opens.
- When you finish, it turns, waves goodbye, gives a little hop and walks off
  to the left.

Idle while the bubble is open
- Breathing, a gentle sway, blinking, looking left and right, and a small
  hand fidget now and then.

Each feeling moves its own way
- Joy bounces, Sadness walks slowly with a drooping head, Anxiety takes quick
  short steps and jitters, Anger leans in and stomps, Fear tiptoes and
  glances around, Fed up sways, Calm walks evenly, Sleepy sways, yawns,
  stretches and walks slowest.

## Fixed: dark flashes on the character

The X server keeps no pixels outside a shaped window. When a new frame was
larger than the last one (most visibly when the character turned around),
the newly uncovered part flashed the dark background colour until Tk repainted
it. Each frame now widens the outline to cover both frames, paints the new
picture (waiting until the server has drawn it), and only then trims the
outline. X errors on MOODI's own shaping connection (for example a window
closing mid-request) are now ignored instead of ending the program.
