# MOODI 0.29.1

## Tickles and catch, fixed

Tickling MOODI's belly now gives one happy giggle instead of endless giggling, and catching the pointer works much more reliably: on top of MOODI, high above it, and when MOODI has been resting.

- **Tickles:** one giggle each time the pointer comes onto the belly. When
  it's over, MOODI smiles and stops. To tickle again, move the pointer off
  the belly and back.
- **Catch works more often.** It used to fail in a few ways, now fixed:
  - With the pointer right on top of MOODI, no game ever started. Now MOODI
    gives you a shy smile, then jumps up to catch it.
  - A pointer high above MOODI could start a game MOODI could never reach,
    so it always missed. MOODI now leaps higher, and a game only starts when
    the pointer is within its reach.
  - While MOODI was resting it ignored the pointer, which was a good part of
    the time. Now, once MOODI has rested for its 30 seconds, keeping the
    pointer near wakes it up to play.
  - The catch itself is more forgiving: the pointer counts as caught at
    MOODI's hands or anywhere on its upper half during the leap.
  - The pause between games is shorter: about 12 seconds instead of 20.

## Notes

- Your journal is not changed by this update.
- Tested on Linux with 118 unit tests and 20 desktop smoke tests. Not tested
  on a Windows computer.
