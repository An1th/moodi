# MOODI 0.19.0

## The weekly report, rearranged

Each day's column now has these four rows, in this order:

1. Tasks done: the tasks you ticked off that day.
2. Work progress: what you wrote under "Work progress / next step", with the
   time and the project or issue.
3. Brainstorming ideas: what you wrote under "Brainstorming ideas".
4. How did I feel overall that day: a short summary of the day.

"Still open for next week" comes last, under the table.

## The summary of the day

The summary is written by MOODI from that day's check-ins, without the AI
model, so it is there for every day straight away. It says:

- the main feeling and the others ("Mostly motivated (2 of 3 check-ins), and
  also sad"), or that the day was mixed, or the same all day;
- how the day began and ended, when those differ;
- the pressure, as low, moderate, high or very high, with the average and
  the highest moment;
- the strongest feeling (intensity 4 or 5) and when.

A day without check-ins has no summary.

Under the summary are the notes you wrote about your feelings that day, each
with its time and shortened to about 160 characters. Quick updates typed in
the bubble are among them. The separate "Feeling & context" and "Quick
updates" rows from 0.18.0 are gone.

"Save as a file" uses the same four rows in the Markdown and CSV files.

Tested on Linux with 74 unit tests and 11 desktop smoke tests.
