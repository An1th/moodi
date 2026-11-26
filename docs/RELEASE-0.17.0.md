# MOODI 0.17.0

## Weekly report

A new option, "Weekly report", in the character's right-click menu and in the
control window.

- It opens a table of the week from Monday to Sunday. Each day is a column,
  and the tasks you ticked off that day are listed in it, in the order you
  finished them. Today's column is highlighted.
- The heading shows the dates and how many tasks you finished that week.
- Under the table, "Still open (for next week)" lists the tasks you have not
  ticked yet, with a button to open the to-do list and add more.
- "Previous week" and "Next week" move through earlier weeks.
- "Save as a file" writes the table as Markdown or as a CSV file that opens
  in a spreadsheet.
- On Sundays, when MOODI offers your daily summary, the bubble also has a
  "See my week" button.
- The table updates straight away when you tick a task.

## A change to "Clear finished tasks"

Clearing finished tasks used to delete them. Now it only takes them off the
to-do list; they are kept in the journal so the weekly report can show them.
Removing a task with the cross still deletes it completely.

Tasks that were cleared before this version were deleted at the time and
cannot be brought back, so this week's table may be missing some.

Tested on Linux with 71 unit tests and 11 desktop smoke tests.
