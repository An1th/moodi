# MOODI 0.28.0

## Friendly reminders, longer rests and flying kisses

Reminders now sound like a friend: "Hey there! Hope you're not too stressed about the deadline. This is a friendly reminder that it is due in about 1 hour. Keep going, you can do it!" MOODI also rests for at least 30 seconds, and sends you a flying kiss with hearts every two hours.

- **Friendly reminders:** every reminder speaks warmly now:
  - **An hour before a deadline:** "Hey there! Hope you're not too stressed
    about the deadline. This is a friendly reminder that "Submit the report"
    is due at 12:00 pm, in about 1 hour. Keep going, you can do it! How is it
    going?"
  - **At the deadline:** "Hey there, it's 10:00 pm! Did you submit it? I
    promised to check on it. Whatever the answer, I'm proud of you for
    working on it."
  - **Not yet or running behind:** "That's okay, no stress. You can still do
    it!"
  - **Done:** "Yay, well done! You did it."
  The greeting and the cheer change a little each time.
- **Rests last at least 30 seconds:** sleeping on the ground, napping on the
  cloud and meditating last 30 to 60 seconds. The pointer passing close by no
  longer wakes MOODI in the first 30 seconds. Clicking MOODI, a pop-up or a
  reminder still wakes it.
- **Flying kisses every two hours:** MOODI puts a hand to its lips, blows you
  a kiss with heart eyes, and hearts float up. It waits for a free moment
  (never in the middle of a pop-up, a rest or a walk). If MOODI isn't staying
  on screen, it walks in to send the kiss with a few kind words.
  - To switch it off or on, right-click MOODI and use **Flying kisses every
    2 hours**. It stays quiet while prompts are paused.
  - **Play > Flying kiss** sends one right away.

- A small fix: "remind me about it exactly in 5 min" now names the reminder
  after your task, instead of "It exactly".

## Notes

- Your journal is not changed by this update.
- Tested on Linux with 118 unit tests and 19 desktop smoke tests. Not tested
  on a Windows computer.
