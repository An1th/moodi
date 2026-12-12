# MOODI 0.26.0

## Reminders an hour before a deadline

Give a task a time, like "Deadline today at 12:00 pm", and MOODI walks up an hour before to remind you and ask how it is going.

- **Times in deadlines:** MOODI now reads the time as well as the day:
  "today at 12:00 pm", "by 5pm", "tomorrow at 10", "at 12.30", "by noon",
  "in 2 hours". The list shows it under the task, for example "due today at
  12:00 pm". A time with no day means today, or tomorrow if that time has
  already passed. In the Edit box you can type a time too ("tomorrow at 5 pm").
- **An hour before:** MOODI walks up and says what is due and when, then asks
  how it is going. You can answer:
  - **Done!** ticks the task off,
  - **On track** keeps "on track" under the task,
  - **Running behind** keeps "running behind" under the task. MOODI
    encourages you and offers to move the deadline.
- If you write a task down less than an hour before it is due, MOODI checks
  in halfway there instead. Each deadline gets one reminder. If you move the
  deadline, it gets a new one.
- These reminders come even when automatic prompts are paused, because you
  asked for that time yourself.
- If MOODI was closed at the hour mark, it reminds you as soon as it starts,
  as long as the deadline has not passed yet.

## Notes

- Tasks you already wrote keep their dates. To add a time to one, press Edit
  and type it in the Due box, for example "today 12:00 pm".
- Your journal is kept as it is. The update adds two empty columns to the
  to-do list: when the reminder was given, and your last answer.
- Tested on Linux with 110 unit tests and 17 desktop smoke tests. Not tested
  on a Windows computer.
