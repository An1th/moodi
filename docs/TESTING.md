# Manual first-day test

1. Start MOODI. The character walks in from the left edge along the bottom of the screen, stops near the bottom-left corner, and opens its speech bubble. Confirm its feet step while it moves.
2. Choose Happy: Joy appears. Choose Sad: Sadness appears. Try every feeling.
3. Choose pressure and intensity. Save. Verify a short acknowledgement, a turn, and a walk off-screen. Open the minimized MOODI control window from the taskbar and use My day to verify the entry.
4. Invite MOODI from the control window and wait for it to walk in again. Choose a mood and pressure, then Add more. Verify the choices carry into the form; save a topic, context, idea, and work-progress note.
5. Drag the character. Confirm no bubble opens from dragging and that subsequent bubbles fit on-screen.
6. Right-click to open My day. Check the reflection, illustrated report, and details; export Markdown, JSON, and PNG.
7. Quit through the character menu or the control window and reopen. Entries persist and the last saved character returns.
8. Set reminders to five minutes for a quick test. Finish or dismiss the current visit and verify that the character walks off-screen. It should walk back when the interval elapses. Keep working in another app. A bubble should appear without forcing keyboard focus away from your app. The full form should stay closed.
9. Snooze for ten minutes. Pause and confirm no automatic prompts appear. Manual check-ins still work. Hide the character for ten minutes and confirm it returns.
10. Set the daily-summary time to one minute ahead. If today's invitation was already offered, use a temporary data folder or test the next day. It should appear once as a bubble; See my day opens the correct report.
11. Restore your preferred 60-minute interval and 20:00 summary time.
12. Friends (needs a second MOODI, for example on another computer or with `python3 main.py --data-dir ./friend-test`): open Friends from the right-click menu, enter a name and turn friends on. Note the code. In the second MOODI, turn friends on and add that code. Within about 20 seconds the first MOODI should say the other wants to be friends; press Accept. Send a hi from the Friends window and check that the other MOODI waves and offers Wave back. Type `send hearts to <name>` in the quick update box and press Enter: hearts should arrive, and no journal entry is saved for it. Turn the network off and send again: a message about the internet connection appears.
13. Updates: on a computer with an older MOODI (0.23.0 or later), wait a minute after starting, or use Check for updates in the right-click menu, once GitHub has a newer version. MOODI should say a new version is ready, with what is new, Update now and Later. Press Later: the control window still shows Update MOODI. Press Update now: MOODI says it is updating, closes, and starts again by itself within a few seconds, then says it is updated. Check that your check-ins are all there, that a copy of the journal is in the backups folder next to it, and that the old program files are in .update-backup in the MOODI folder.
14. On Windows, repeat launch/save/reopen/reminder/export/drag/transparency flows. Windows desktop QA has not been performed on this Linux development machine.

The app must stay running for reminders. No notification can appear on a powered-off computer or through a locked desktop. After waking, one overdue prompt is offered; missed prompts do not pile up.

The four desktop smoke tests include a real timed entry/exit animation, animated feet, returning via the application timer, completion from the full form, and leaving the control window available while the character is off-screen.
