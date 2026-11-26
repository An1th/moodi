# MOODI 0.13.0

## Four more feelings

Motivated, Demotivated, Productive and Unproductive join the list, so there
are twelve feelings to choose from. Each has its own character:

- Motivated: Spark. Pink, flame-like hair, a sweatband, a set look and a grin.
  Walks fast and bounces.
- Demotivated: Slump. Grey, flat hair over the forehead, heavy eyelids. Walks
  slowly with its head down.
- Productive: Focus. Lime green, neat hair with a pencil behind the ear.
  Brisk and steady.
- Unproductive: Drift. Sand coloured, tufts in every direction, eyes
  wandering apart. Sways about and looks around.

They work everywhere the other feelings do: the bubble, the full check-in
form, My day, the comic, the share cards and the exports. The share card's
"mood mix" now lists only the feelings you recorded that day (the eight most
frequent if there are more), because twelve rows do not fit.

## To-do list

- The check-in bubble has two columns now. The check-in is on the left and
  your to-do list is on the right.
- Tick a task when it is done. It is struck through and moves below the open
  tasks, and MOODI gives a little hop and sends two hearts. Untick it to put
  it back.
- Type a new task in the field under the list and press Enter (or Add).
- The bubble shows up to six tasks. "Open the full list" opens a window with
  all of them, where you can also remove a task (the cross) or clear the
  finished ones. The same window opens from the right-click menu and the
  control window.
- Open tasks stay on the list from day to day until you tick or remove them.
  Finished tasks are shown for the rest of that day.
- Tasks you finish appear under "Tasks finished" in that day's summary and in
  its Markdown export. The JSON backup includes the whole list.
- The list is stored in the same private journal file on your computer.

Ticking or adding a task does not count as a check-in and does not close the
bubble.

Tested on Linux with 52 unit tests and 8 desktop smoke tests. The wider
bubble has not been tried on a small laptop screen or on Windows.
