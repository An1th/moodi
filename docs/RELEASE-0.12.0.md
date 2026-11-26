# MOODI 0.12.0

## A quick update, right in the bubble

The check-in bubble has a small text box under the intensity and pressure
choices. Click in it and type a line or two about what you are doing or how
it is going.

- Enter saves the moment together with your words. Save moment does the same.
- Shift+Enter starts a new line.
- The words are saved as the note of that check-in, so they appear in My day,
  in exports, and (if you use it) in the AI reflection, like any other note.
- The box is optional. Leave it empty and the bubble works as before.
- Add more… carries what you typed into the full form.
- If you close the bubble without saving, the words are still there the next
  time it opens.
- After saving with words, MOODI answers "Got it, your update is saved with
  this moment."

You still need to choose a feeling and a pressure before saving.

## How typing works on Linux

The bubble is a bare window without a frame, and Linux desktops never give
the keyboard to such windows. The bubble still appears that way, so it does
not pull the keyboard away from the app you are working in. When you click in
the text box, the bubble turns into a normal window (asked to have no title
bar) so that your typing goes to it. It may blink once at that moment.

Tested on Linux with real key presses under a bare X server: 44 unit tests
and 7 desktop smoke tests pass. It has not been tried under GNOME or KDE, so
some desktops may show a title bar on the bubble after the click.
