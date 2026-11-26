# MOODI 0.5 · Walk in, check in, walk away

- MOODI starts off-screen and walks in from the right edge for a visit.
- A walking gait animates the feet, hands, body bounce, and direction.
- The speech bubble appears after arrival, without forcing keyboard focus.
- A saved quick update gets a brief acknowledgement followed by automatic departure.
- Completing a full form or dismissing a visit sends the character away.
- The reminder timer keeps running while the character is hidden; the next default visit is 60 minutes after saving/dismissing.
- Snooze sends it away for ten minutes. No missed-visit burst occurs after sleep.
- A minimized taskbar control window provides access to invitation, notes, reports, settings, pause, and quit while the character is away.
- Off-screen idle animation stops to avoid unnecessary drawing.
- Existing journal data, settings, optional AI, and illustrated reports are preserved.

Verified on Linux with a timed walking lifecycle test, desktop regression tests, and unit tests. Windows desktop and live AI testing remain outstanding. Automatic startup at login is not installed.
