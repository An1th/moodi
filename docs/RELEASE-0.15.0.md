# MOODI 0.15.0

## Font

MOODI asked for Segoe UI, a Windows font. On Linux it is missing, and Tk
quietly replaced it with a typewriter-style font. MOODI now looks at the fonts
your computer has and picks a normal sans-serif one (Ubuntu, Noto Sans,
Cantarell, DejaVu Sans and others are tried in turn). Menus, lists and text
fields use the same font.

The line printed in the terminal at start now ends with the font in use, for
example "font: Ubuntu". To choose one yourself:

    MOODI_FONT="Noto Sans" ./start-linux.sh

If the Python that runs MOODI offers only typewriter fonts, MOODI says so in
the terminal.

## A warmer, fuller AI reflection

The instructions given to the local model were rewritten.

- It speaks to you as "you". It used to tell your day as "I".
- The reflection is three short paragraphs (180 to 300 words): the day in
  order, staying with each feeling and what it was about; the hardest moments
  and what you got through; how the day ended and something to be proud of.
- Observations are full sentences that tie a feeling to a time of day or to
  your notes, in place of two-word labels.
- "A small next step" is now three or four sentences: it first acknowledges
  the hardest part of the day, then offers one small thing to try as an
  invitation, then encourages you.
- If the first answer comes back thin (a short summary, label-like
  observations, a one-line next step), MOODI asks the model once more for a
  fuller, warmer version and keeps the better of the two. A reflection can
  therefore take about twice as long as before.
- The model gets more room to read a long day of notes.

The rules about honesty stay: only what you logged, no guessed causes, no
diagnosis.

To get the new style for a day that already has a reflection, open the AI
reflection window and generate it again.

Tested with 63 unit tests and 10 desktop smoke tests, using stand-in answers
for the model. The wording of a real llama3.2 answer was not checked here,
because the model runs only on your computer.
