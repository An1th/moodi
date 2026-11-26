# MOODI 0.14.0

## Kind words instead of the full show

MOODI used to run in every 20 to 30 minutes, dance, jump, send hearts and run
off. Now it walks in every 20 minutes and says something, like a companion
checking on you.

- The 20 minutes count from your last check-in (or from MOODI's last visit).
  With the usual hourly check-in that means words at 20 and 40 minutes, then
  the next check-in.
- For one hour after you record a feeling, the words fit that feeling. Say you
  are sad, and for the next hour MOODI comes back with lines such as "Are you
  still sad? Don't worry, it's just a matter of time." and "Can you smile a
  bit for me, please?"
- The line changes from visit to visit. MOODI never says the same one twice
  in a row.
- Every visit also carries the reminder: "Stay hydrated. Please take a break
  and drink something. I care about you." When no feeling was recorded in the
  last hour, the reminder is shown alone.
- A small gesture goes with the words: hearts for comfort (sad, overwhelmed,
  worried, demotivated, fed up, unproductive), a little jump for good news
  (happy, motivated, productive), a wave otherwise.
- The bubble stays about 15 seconds, or until you press "Thank you, MOODI" or
  click the character. It asks nothing, is not saved as a check-in and does
  not move the check-in clock. A check-in that is due takes its place.

## The words

Your lines are used as written (with capitals and apostrophes tidied):

- Motivated: "You are doing a great job." / "Keep working on it."
- Sad: "Are you still sad? Don't worry, it's just a matter of time." /
  "Can you smile a bit for me, please?"
- Happy: "Keep smiling, you look beautiful."
- Overwhelmed: "Take a deep breath." / "Calm down, it's gonna be alright."
- Demotivated: "You can still do it."
- Frustrated: "Relax."

So that MOODI can say something different each time, every feeling has at
least two lines; one or two were added in the same spirit where only one was
given, and the feelings without any (Worried, Fed up, Calm, Sleepy,
Productive, Unproductive) got lines of their own. All of them are in
`moodi/words.py`, one list per feeling, and can be changed there.

## Still there

The dance, jump and hearts are in the right-click menu under Play, and a
double-click still gives a jump and hearts. The menu switch is now called
"Drop by with kind words every 20 minutes".

Tested on Linux with 57 unit tests and 9 desktop smoke tests.
