# MOODI 0.27.0

## Ask MOODI for a reminder

Tell MOODI in your own words, like "Hey MOODI, I have a deadline at 10:00 pm. Remind me in 5 minutes and make sure that I have submitted at the deadline." It adds the deadline to your list, reminds you when you asked, and at the deadline asks whether you submitted it.

- **Where to type it:** in the pop-up's quick update box (no feeling needed),
  in the Ask MOODI window, or in the to-do list.
- **What MOODI understands:**
  - "Remind me in 10 minutes to drink water"
  - "Remind me tomorrow at 8 to pay the rent"
  - "Submit the report at 9 pm. Remind me 30 minutes before."
  - "Make sure I submitted the abstract by 11 pm"
  - "Deadline tomorrow at 10 am, remind me at 9 am and check with me at the deadline"
- MOODI answers with what it set, for example: I put "Deadline at 10:00 pm"
  on your list, due today at 10:00 pm. I'll remind you at 5:05 pm, and at
  10:00 pm I'll check that you submitted it.
- **When the time comes,** MOODI walks up with the reminder and how long is
  left. Answer **Done!**, **Thanks** or **Again in 10 min**.
- **At the deadline,** MOODI asks "Did you submit it?":
  - **Yes, submitted!** ticks the task off.
  - **Not yet** gets a word of encouragement. MOODI asks again 15 minutes
    later and offers to move the deadline.
- Reminders come on time, even while prompts are paused. If a check-in
  pop-up is open and you aren't typing in it, MOODI puts it away and asks
  again later.
- If you move the deadline, the check at the deadline moves with it.
  Removing the task removes its reminders. A task already ticked off gets
  no more reminders.
- If you ask for a reminder close to the deadline, it replaces the automatic
  one an hour before, so MOODI doesn't come twice.

## Notes

- Your journal is kept as it is. The update adds a small table for the
  reminders you ask for.
- Tested on Linux with 117 unit tests and 18 desktop smoke tests. Not tested
  on a Windows computer.
