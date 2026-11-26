# MOODI 0.5.1 · Character only

- Removed the desktop character’s ground oval and decorative sparkles; no backdrop or halo is drawn.
- Made the character canvas explicitly borderless, including keyboard focus highlighting.
- Removed the expanded Linux shape mask that could expose an opaque colored rim.
- Clip both Tk’s native client surface and outer wrapper to the character silhouette.
- Update the shape on every animation frame to follow moving feet, hands, and body without a padded background.
- Preserve speech-bubble check-ins, walking visits, hourly scheduling, journal entries, and reports.

Verified native transparency on both Linux window surfaces across all seven moods and 21 walking frames, plus the real timed walk-in/update/walk-out/return test. Windows visual testing remains outstanding.
