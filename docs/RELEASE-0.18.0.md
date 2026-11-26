# MOODI 0.18.0

## More in the weekly report

The weekly table still has one column per day, Monday to Sunday. Each day now
has four bands, one under the other:

- Tasks done: the tasks you ticked off that day (as before).
- Feeling & context: every check-in of the day with its time and feeling, the
  project or issue if you gave one, and what you wrote under "What is behind
  this feeling?".
- Ideas & work: your brainstorming ideas and work progress notes, with the
  time.
- Quick updates: what you typed in the small box in the check-in bubble.

The table updates when you save a check-in. "Save as a file" includes the new
bands in both the Markdown and the CSV file.

## How quick updates are told apart

A quick update and a "Feeling & context" note used to be stored in the same
place. From this version on, words typed in the bubble are marked as a quick
update when they are saved. Quick updates saved before this version carry no
mark, so they appear under Feeling & context for those days.

A quick update is shown once, under Quick updates. Its feeling and time still
appear under Feeling & context.

Tested on Linux with 73 unit tests and 11 desktop smoke tests.
