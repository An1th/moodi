# MOODI 0.22.0

## Friends

Every MOODI can now have its own friend code, so friends can send each other
a hi or hearts.

- Open **Friends** from MOODI's right-click menu or from the control window.
  Choose the name your friends will see and press **Turn on friends**. Your
  MOODI gets a six-letter code, like `K7Q-3PX`, with a Copy button.
- To add a friend, type their code under **Add a friend**. Their MOODI walks
  up to them and asks whether to accept. If you both add each other's code,
  you are friends straight away.
- To send something: right-click MOODI, **Friends**, then **Say hi to Maya**
  or **Send hearts to Maya**. The Friends window has the same buttons. You can
  also type `send hi to Maya` or `send hearts to Maya` in the pop-up's quick
  update box and press Enter. That is sent to Maya and is not saved in your
  journal.
- When a hi arrives, MOODI waves and says who it is from, with a **Wave back**
  button. Hearts make MOODI send hearts, with **Send hearts back**. A friend
  never interrupts a check-in: the message waits until the pop-up is closed.
- MOODI checks for new messages every 20 seconds while it is running.
- **Remove** takes a friend off both lists. **Turn friends off** stops all
  checking; your code and friends are kept for when you turn it on again.

## What is shared

Friends are off until you turn them on. When they are on, the friends server
(a free Firebase project called moodi-friends) only stores your chosen name,
your friend code, the codes you added and the hi or hearts on their way.
Messages are deleted from the server as soon as your MOODI has read them.
Nothing from your journal, feelings, notes or to-do list is sent.

The server rules are in `firebase/database.rules.json`. They make sure that
only accepted friends can send you anything, that nobody can read another
person's messages or requests, and that a message can only be a hi or hearts
with the sender's real account.

The account details for your MOODI are kept in `friends.json` next to your
journal. No new Python packages are needed.

## Notes

- Your journal is not changed by this update.
- Tested on Linux with 85 unit tests and 13 desktop smoke tests (the friends
  tests use a stand-in server). The server rules were checked against the
  real Firebase project with three test accounts. Not tested on a Windows
  computer.
