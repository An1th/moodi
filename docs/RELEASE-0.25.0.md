# MOODI 0.25.0

## A little personal assistant

MOODI sorts your quick updates by itself, keeps track of deadlines, reminds you each day and answers questions about what you told it. Tasks can be edited now, and MOODI sleeps on its back.

- **Edit a task:** every open task in the to-do list has a small Edit button, in
  the pop-up and in the full list. It opens a box where you can change the
  words and the deadline. Type the deadline the way you would say it
  (Friday, tomorrow, 15 Dec, next week) or leave it empty for no deadline.
  Enter saves, Escape cancels.
- **Quick updates are sorted for you:** write everything in the small box and
  press Enter. MOODI reads each sentence and puts it where it fits:
  - "Need to send the draft to Ana by Monday" becomes a to-do due Monday,
  - "Finished chapter 2" goes to work progress,
  - "What if we tried a smaller sample" goes to ideas,
  - anything else is kept as the note.
  A short label at the start, like "Thesis:", becomes the topic. You can also
  say it yourself with `todo:`, `progress:`, `idea:` or `note:`. MOODI shows
  how it filed your words, for example "Filed as 1 to-do (due Monday), work
  progress and a note." It still asks for a feeling and the pressure first.
- **Deadlines:** a task with a date in it ("Submit the report by Friday")
  keeps that deadline, and the list shows "due Friday" under it, in red once
  it is overdue. On its first visit each day MOODI lists what is due in the
  next three days and anything overdue. On the day itself it reminds you once
  more after 3 PM. **Open my to-do list** takes you straight to the list.
- **Ask MOODI:** type a question in the quick update box, such as "Did I tell
  you about the telescope proposal?", and MOODI answers in the pop-up. A
  question is never saved as a check-in. For a longer talk, right-click MOODI
  and choose **Ask MOODI…** (it is also in the control window). It
  understands questions like:
  - "Did I mention the funding meeting?" (searches everything you wrote),
  - "What is due this week?" or "When is the report due?",
  - "What did I do yesterday?" or "How did I feel on Monday?",
  - "What's on my to-do list?"
- **Sleeping on its back:** when MOODI lies down, on the ground or on its
  cloud, it now sleeps on its back with its face up and its hands on its
  tummy. When it wakes up it stretches.

## Notes

- Everything happens on your computer. Nothing you write is sent anywhere to
  sort it or answer your questions.
- Your journal is kept as it is. The update adds an empty deadline column to
  your to-do list; old tasks simply have no deadline.
- Tested on Linux with 104 unit tests and 16 desktop smoke tests. Not tested
  on a Windows computer.
