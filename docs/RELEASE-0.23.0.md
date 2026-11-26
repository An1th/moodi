# MOODI 0.23.0

## Updates with one button

MOODI now tells you when there is a new version and installs it for you.

- A minute after it starts, and then every six hours, MOODI checks GitHub for
  a newer version. If there is one, MOODI walks up and says so, with a short
  note on what is new and two buttons: **Update now** and **Later**.
- **Update now** first copies your journal into a `backups` folder next to it.
  Then MOODI downloads the new version, replaces its program files and starts
  again by itself. When it is back, it says which version it is now.
- Your journal, your settings, your friends and your `.venv` are never
  replaced. The old program files are kept in `.update-backup` inside the
  MOODI folder, in case you ever need them.
- If anything goes wrong (no internet, a broken download, a file that cannot
  be written), nothing is changed and MOODI says what happened.
- **Later** hides the message until the next day. The update is still in the
  right-click menu (**Update MOODI to …**) and in the control window.
- **Check for updates** in the right-click menu checks straight away.

## Notes

- This is the first version with the update button, so getting to 0.23.0
  itself is the last time you need to update by hand.
- Updates come from the GitHub repository An1th/moodi, which has to be public
  for this to work.
- Tested on Linux with 94 unit tests and 14 desktop smoke tests, plus a test
  with two real MOODI processes handing over after a restart. Not tested on a
  Windows computer.
