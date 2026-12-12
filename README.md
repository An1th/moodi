<p align="center">
  <img src="docs/banner.svg" width="100%" alt="MOODI: My Own Observations, Dreams &amp; Ideas. Your little AI companion for the emotions, ideas, and stories behind every day.">
</p>

A Clippy-style walking emotion companion that asks how you feel while you work, saves your ideas and work progress, and helps you look back on your day.

This is the desktop prototype that follows the original MOODI idea. It opens real desktop windows, rather than a web page. The base journal works offline without an account or API key. Illustrated reports use Pillow; an optional AI reflection runs on a free local model on your own computer (through Ollama), with no API key.

## Try it on Linux

1. Extract **moodi-desktop.zip** into your Downloads folder.
2. Open a terminal and run:

   ```bash
   cd ~/Downloads/moodi-desktop
   bash setup-linux.sh    # once, to enable illustrated reports and start at sign-in
   bash start-linux.sh
   ```

   Setup creates a project-local `.venv`, installs Pillow from PyPI, and registers MOODI for desktop sign-in. For a manual launch of the base journal, run `python3 main.py`. If venv is missing, install your distribution’s Python venv package first.
3. MOODI walks in from the left edge of your screen, stops near the bottom-left corner, and asks how you feel in a speech bubble. Only the character and its ground shadow are visible: no box around it.
4. Choose a feeling and a pressure rating (0 none – 5 very high), then **Save moment**. Feeling intensity starts at a visible 3/5 and can be changed before saving. The character changes with your feeling.
5. After saving, MOODI briefly acknowledges your update, turns, and walks off-screen. Choose **Add more…** before saving for context, project/issue notes, ideas, and work progress. Your quick mood and ratings are carried into the full form.
6. Open the minimized **MOODI · Running between visits** window from your taskbar to invite MOODI, open your day, change settings, pause visits, or quit. While the character is present, its right-click menu also offers these actions. Quit and reopen to check that entries persist.

## Walking visits

MOODI now visits rather than staying on your screen:

1. It starts off-screen and walks in for the first check-in.
2. It stops before showing its bubble, without forcing keyboard focus away from your work.
3. Save a quick update: it acknowledges it for about a second, turns, and walks out.
4. Save/skip/close a full check-in or dismiss the bubble: it walks out. Unsaved free-text notes still require discard confirmation.
5. The timer continues while the character is off-screen. It walks back for the next check-in, by default **60 minutes after saving or dismissing the last one**.
6. Snooze sends it away and brings it back after ten minutes instead.

While it walks or runs you see the character from the side: one eye, a small nose, arms and legs swinging front to back. When it stops it turns on the spot to face you before the bubble opens, and it turns to the side again before it leaves. Only the character is drawn on the desktop: no background card, halo, sparkles, or ground oval. On Linux, both native window surfaces are clipped to the current animation frame so an expanded background mask cannot leave a colored rim. Hidden idle animation is stopped to avoid unnecessary drawing between visits. The character waits if you have not answered; it does not invent or auto-save an update. The daily invitation at 8 PM also uses a walking visit.

A normal control window is minimized to your taskbar at launch so the app remains accessible while the character is away. **Invite MOODI now** starts a manual visit. Minimize this control window to keep reminders running; closing it or choosing Quit stops the application.

## The little companion

- **Click the character:** open its speech bubble, or dismiss the current bubble and send it walking away.
- **Quick update in the bubble:** under the feeling buttons there is a small text box. Click in it, type a line or two about what you are doing, and press Enter (or Save moment). MOODI sorts what you wrote: a sentence like "Need to send the draft to Ana by Monday" becomes a to-do due Monday, "Finished chapter 2" goes to work progress, "What if we..." goes to ideas, and the rest is kept as the note. A short label at the start ("Thesis: ...") becomes the topic, and `todo:`, `progress:`, `idea:` and `note:` tell MOODI where a line belongs. It still asks for a feeling and the pressure first, and shows how it filed your words. Shift+Enter starts a new line, and Add more… carries your words into the full form.
- **To-do list in the bubble:** the right side of the check-in bubble shows your to-do list. Tick a task when it is done (MOODI gives a little hop and two hearts), or type a new one and press Enter. The bubble lists every task (a very long list scrolls inside it); **Open the full list** opens the same list in its own window, where you can also remove tasks or clear the finished ones. The same list opens from the right-click menu and the control window. The **Edit** button next to an open task lets you change its words and its deadline (Friday, tomorrow at 5 pm, 15 Dec, next week, or empty for none). Open tasks stay from day to day; tasks you finish are listed under "Tasks finished" in that day's summary.
- **Deadlines and reminders:** a task with a date in it ("Submit the report by Friday") keeps that deadline and shows "due Friday" under it, in red once it is overdue. A time works too: "Deadline today at 12:00 pm", "by 5pm", "tomorrow at 10", "by noon", "in 2 hours". On its first visit each day MOODI lists what is due in the next three days and anything overdue, and on the day itself it reminds you again after 3 PM.
- **An hour before a deadline with a time:** MOODI walks up with a friendly reminder ("Hey there! Hope you're not too stressed about the deadline. This is a friendly reminder that ... is due at 12:00 pm, in about 1 hour. Keep going, you can do it!") and asks how it is going. **Done!** ticks the task off, **On track** and **Running behind** are kept under the task, and after Running behind MOODI offers to move the deadline. A task written down less than an hour before is checked on halfway there. These reminders come even while prompts are paused.
- **Ask for a reminder:** say it in your own words in the quick update box, the Ask MOODI window or the to-do list: "Hey MOODI, I have a deadline at 10:00 pm. Remind me in 5 minutes and make sure that I have submitted at the deadline." MOODI adds the deadline to your list, comes back at the time you asked (**Done!**, **Thanks**, **Again in 10 min**) and at the deadline asks "Did you submit it?" (**Yes, submitted!** ticks it off; **Not yet** means it asks again 15 minutes later and offers to move the deadline). It also understands "remind me in 10 minutes to drink water", "remind me tomorrow at 8 to pay the rent" and "remind me 30 minutes before". No feeling is needed and nothing is saved as a check-in. Reminders come on time, even while prompts are paused.
- **Ask MOODI:** type a question in the quick update box ("Did I tell you about the telescope proposal?", "What is due this week?", "What did I do yesterday?", "How did I feel on Monday?") and MOODI answers from your journal and to-do list. Questions are never saved as check-ins. Right-click MOODI, **Ask MOODI…** (also in the control window) opens a window for a longer talk. Everything stays on your computer.
- **Double-click the character:** it jumps and sends up a few hearts.
- **Drag the character:** move it around your screen. Moving it does not open a bubble.
- **Right-click:** open the menu for check-in, ideas/progress, daily reports, settings, pause, hide, and quit.
- **Hourly check-in:** the character walks in, then opens a speech bubble; the full journal stays closed unless you choose to open it.
- **8 PM:** a bubble offers your daily report; click **See my day** to open it, or **Later** to keep working.
- **Ask me in 10 minutes:** snooze the check-in.
- **× on the bubble:** dismiss this check-in and send MOODI walking away until the next full interval; the timer keeps running.
- **Walk away for 10 minutes:** temporarily send the character away; it walks back after ten minutes. This does not pause the normal reminder schedule.
- **Pause automatic prompts:** available in the right-click menu. Manual check-ins remain available.
- **Play:** in the right-click menu. Dance, Jump, Send hearts, or The whole show. If MOODI is away it runs in, performs, and runs off again.
- **MOODI stays on screen:** after the first walk-in MOODI stays near the bottom-left corner instead of walking away after each check-in. Its eyes and face follow your mouse pointer, it waves when the pointer comes back near it, and now and then it lies down for a nap (moving the pointer close or clicking wakes it), waves, hops or stretches. Untick **Stay on screen** in the right-click menu to go back to the old way, where MOODI walks in for each visit and leaves again. **Walk away for 10 minutes** still sends it off for a while.
- **Faces and rests:** MOODI has 25 faces (happy, sad, angry, surprised, scared, excited, tired, confused, thinking, worried, bored, relaxed, proud, shy, embarrassed, disgusted, amazed, in love, laughing, crying, determined, hopeful, sleepy, cheeky and jealous), each with its own gesture. It makes the matching face when you choose a feeling, when you drag it, double-click it or tick off a task, when friends send something, and now and then by itself. Right-click, **Play**, **Faces** shows any of them. When MOODI rests (for at least 30 seconds; the pointer passing by does not wake it before then) it lies down on its back (and stretches when it gets up), meditates cross-legged on a small mat, or naps on a floating cloud; **Play** has **Meditate** and **Nap on a cloud** too.
- **Playing with the pointer, like a little kid:** bring the pointer close and MOODI waves; rest it on MOODI's belly and it giggles and wriggles (once for each touch); keep it near MOODI (or on it) for a moment and MOODI hops, turns sideways and runs after it (spinning round when you change direction), leaps off the ground to catch it, hugs it with hearts when it does (or shrugs when it misses), and walks home. It does not play during a pop-up or a reminder, wakes from a rest to play once it has rested its 30 seconds, waits about 12 seconds between games, and ignores the taskbar below it. Switch it off or on with **Play with the pointer (wave, tickles, catch)** in the right-click menu.
- **Flying kisses:** every two hours MOODI blows you a flying kiss and hearts float up. It waits for a free moment, never in the middle of a pop-up or a rest, and stays quiet while prompts are paused. Switch it off or on with **Flying kisses every 2 hours** in the right-click menu; **Play > Flying kiss** sends one right away.
- **Friends:** every MOODI can have its own friend code (like `K7Q-3PX`). Open **Friends** from the right-click menu or the control window, choose the name your friends will see and press **Turn on friends**. Share your code; when a friend adds it, your MOODI walks up and asks whether to accept. Friends can then send each other a hi or hearts: right-click MOODI, **Friends**, **Say hi to Maya**, or type `send hi to Maya` (or `send hearts to Maya`) in the pop-up's quick update box and press Enter. When a hi or hearts arrives, MOODI waves or sends hearts and offers to answer. Friends are off until you turn them on. Only your chosen name, your friend code, the codes you add and the hi or hearts you send go to the friends server (a free Firebase project); your journal never leaves your computer.
- **Updates with one button:** MOODI checks GitHub a minute after it starts and then every six hours. When there is a newer version, MOODI walks up and says so, with a short note on what is new and two buttons: **Update now** and **Later**. Update now backs up your journal, downloads the new MOODI, replaces the program files and restarts MOODI by itself. Your journal, your `.venv` and your settings stay as they are, and the old program files are kept in `.update-backup`. After **Later**, MOODI asks again the next day; the update is also in the right-click menu (**Update MOODI to …**) and in the control window. **Check for updates** in the right-click menu checks straight away.
- **Minimise the pop-up:** the **–** button next to **×** tucks the pop-up away. A small speech icon appears above MOODI; click it, or MOODI, to bring the pop-up back exactly as you left it, including anything you had typed or chosen.
- **Kind words every 20 minutes:** on by default. Twenty minutes after a check-in, and every 20 minutes after that, MOODI walks in and says a few words in a small bubble, then walks off after about 15 seconds (or when you press **Thank you, MOODI**). For one hour after you record a feeling, the words fit that feeling (for example "Take a deep breath." after Overwhelmed) and change from visit to visit. Every visit also reminds you to drink something. It asks nothing and does not count as a check-in. Untick **Drop by with kind words every 20 minutes** in the right-click menu to switch it off; pausing prompts stops it too. The lines are in `moodi/words.py` and can be edited there.
- **Quit MOODI:** exits and stops reminders. Use the character menu or the taskbar control window.
- **Keyboard:** when the character has focus, Enter/Space opens the bubble and Shift+F10 opens the menu. Clicking it gives it focus; timed prompts never force keyboard focus away from your work.
- New installations keep the character above other windows. The **Keep the companion above other windows** setting can change this. An existing saved preference is preserved.

Windows uses Tk color transparency. On Linux/X11 (including desktops where Tk runs through XWayland), MOODI uses the X Shape extension for a character-shaped window. If shaping is unavailable, it falls back to a small background behind the character. Window managers can affect stacking. Linux shaping and bubble placement are tested; Windows desktop testing is still needed.

Leave MOODI running between visits.

Your Python installation must include Tkinter. Check with `python3 -m tkinter`; it should open a small test window. If Tkinter is missing, install your Linux distribution's Python Tk package (commonly `python3-tk` or `python3-tkinter`) for the Python interpreter you are using. In a Conda environment, use a Python environment with working Tk support or your system Python with its Tk package.

## Try it on Windows

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/windows/), including **Tcl/Tk and IDLE**.
2. Extract the archive.
3. Double-click **setup-windows.bat** once to enable illustrated reports and startup at sign-in, then **start-windows.bat** to launch now. Or open a terminal in its folder and run:

   ```powershell
   py -3 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python main.py --install-autostart
   .venv\Scripts\python main.py
   ```

This release contains Python source and launchers, not a standalone `.exe`. The implementation uses Python's cross-platform Tkinter interface. Linux is the tested desktop platform for this release; Windows needs a first manual check on a Windows computer.

## Start automatically at desktop sign-in

The Windows and Linux setup scripts register MOODI for the current account. After you sign in to the desktop, MOODI waits five minutes before starting and offering its first check-in. Existing pause settings are respected. Launching MOODI manually still opens it immediately.

If you already installed MOODI, update your copy and run the setup script again to register it. Keep MOODI in the folder you set it up from. If you move the folder, rerun setup from its new location.

## Font

MOODI picks a normal sans-serif font that your computer has (for example Ubuntu, Noto Sans, Cantarell or DejaVu Sans on Linux, Segoe UI on Windows). The terminal line printed at start names it. To use another one, start MOODI with `MOODI_FONT="Font Name" ./start-linux.sh`.

## Weekly report

**Weekly report** is its own entry in the right-click menu and in the control window. It opens a table of the week, Monday to Sunday, with one column per day. Each day shows four rows, one under the other: **Tasks done**, **Work progress**, **Brainstorming ideas**, and **How did I feel overall that day**, which is a short summary of the day's check-ins (main feeling, how the day began and ended, pressure) followed by what you wrote about your feelings. Under the table are the tasks still open for next week. You can go back to earlier weeks, and **Save as a file…** writes the table as Markdown or as a CSV spreadsheet. On Sundays the daily-summary bubble also offers **See my week**.

A task appears on the day you ticked it. **Clear finished tasks** only takes tasks off the to-do list; they stay in the weekly report. Removing a task with the cross deletes it everywhere.

## Your rhythm

- **Every 60 minutes:** a small check-in speech bubble while MOODI is running.
- **At 8:00 PM (20:00):** a speech-bubble invitation to your daily reflection, once per local calendar day. If a quick check-in bubble or full check-in is open, the invitation waits until it is closed. If you start MOODI after 8 PM, today's reflection is offered then.
- **Snooze 10 min:** ask again in ten minutes. Unsaved form changes require confirmation before discarding.
- **Skip this time** in the full form, or **×** on the speech bubble: wait for the next full interval.
- **Pause automatic prompts:** pauses both check-in and daily-summary prompts. You can still save manual check-ins and open your day.
- **Settings:** change the interval (5–240 minutes), daily-summary time, or whether the companion stays above other windows.
- Speech bubbles do not grab keyboard focus. The expanded form appears only after an explicit action; it briefly stays above other windows.
- Leave MOODI’s control window minimized for reminders. The character is hidden between visits.
- After sleep or a long open check-in, prompts do not pile up. A saved or skipped check-in starts a new interval. There are no prompts while the app is closed, the laptop is asleep, or the machine is shut down.
- Use one MOODI instance at a time so reminders are not duplicated.

All times use your computer's local timezone. On this first Linux setup, that is India Standard Time.

## Emotion companions

| Feeling | Companion |
| --- | --- |
| Happy | Joy |
| Sad | Sadness |
| Overwhelmed | Anxiety |
| Frustrated | Anger |
| Worried | Fear |
| Fed up | Disgust |
| Calm / okay | Calm |
| Sleepy | Sleepy (nightcap, closed eyes, floating z’s) |
| Motivated | Spark (pink, flame hair, sweatband) |
| Demotivated | Slump (grey, flat hair, heavy eyelids) |
| Productive | Focus (lime green, neat hair, pencil behind the ear) |
| Unproductive | Drift (sand, messy tufts, wandering eyes) |

The cast is drawn as small chibi figures: a big head with shiny eyes, a round body, bendy arms with hands, short legs with shoes, soft shading and an ink outline. They are original drawings inspired by the Inside Out emotions. Each one can walk, run, wave, hop, jump, dance and send hearts, and each feeling moves in its own way. These are code-drawn interpretations, not official film artwork. Choose a feeling to preview its character; save the check-in to keep it. The calm companion fills the neutral state. Drawings live in `moodi/characters.py`, ready for a future customizable character pack.

## Your daily reflection

**My day** is available at any time, including before 8 PM. Choose any recorded date to review it. It includes:

- Mood counts and your first and last recorded feeling.
- Average and range of your self-rated mental/work pressure.
- Moments with pressure rated 4 or 5.
- Feelings and context grouped by project or issue.
- All brainstorming ideas and work-progress notes, with times.
- A complete check-in timeline.

The base summary is generated locally from your actual entries. An optional AI reflection can be added using the steps below. It makes no guesses about unrecorded hours or causes, and does not diagnose emotional stability. Use the same project/issue spelling across check-ins to group them together.

**Export summary .md** saves a readable daily document. **Export all data .json** downloads a structured backup of all entries and settings. JSON import is not included yet. These features open a Save dialog, letting you choose the destination.

## Illustrated reports and sharing

Open **My day → Day in pictures** for the visual report. Choose **Make illustrated day card** to customize it.

- Mood bars show exact check-in counts, not estimated hours spent in each feeling.
- The pressure chart shows up to your latest eight check-ins, with times and ratings.
- Turn off **Include pressure chart** for a tiny three-panel comic instead.
- A friendly emotion illustration and editable playful caption describe the day.
- Save a **Portrait (1080 × 1350)** or **Story (1080 × 1920)** PNG.
- Cards show the date, mood counts, idea/progress counts, and optional pressure ratings. They never automatically include project names, private notes, full ideas, or the AI reflection.
- **Use AI caption** is available after an AI reflection. Review the copied caption before sharing, especially if you included private context in the request.
- Saving a PNG never posts it. You choose whether and where to share it.

Examples with clearly labeled fictional data: `docs/demo-day-card.png` and `docs/demo-story-card.png`.

## My day as a comic

**My day → My day as a comic** (or **See it as a comic** in the AI reflection window) draws the day as a small comic. The check-ins are split into up to four parts of the day; each panel shows the MOODI character for the main feeling, morning/afternoon/evening, a pressure meter and a caption. With a local AI reflection the captions are written about your day; without one MOODI uses a short line for each feeling. Save it as a portrait (1080 × 1350) or story (1080 × 1920) PNG. Check the captions before sharing: they can draw on your notes.

## Prompt of the day

Under the AI reflection there is a section called **Prompt of the day**. It is a detailed description of your day as one picture (the place, your posture and expression, the things around you, the light), followed by a drawing style. MOODI's local AI writes it on your computer together with the reflection. Without Ollama, MOODI writes a simple one.

Press **Copy the prompt** and paste it into ChatGPT (or another image tool) to get the picture yourself. MOODI does not send anything anywhere and needs no API key. You can say how you look ("a woman with long dark curly hair and glasses"), which MOODI remembers, and press **Write the prompt again** for a new version. The prompt is also part of the daily report and its Markdown export.

## Optional AI reflection (free, on your computer)

The reflection speaks to you as "you", in three short paragraphs that stay with each feeling and what it was about, followed by observations in full sentences and a small next step written with empathy and encouragement. If the model's first answer is too short, MOODI asks it once more for a fuller, warmer one and keeps the better of the two, so a reflection can take two passes.

The reflection runs on a free AI model on your own computer through [Ollama](https://ollama.com). There is no API key or account, and your journal is not sent over the internet.

One-time setup on Linux:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
```

`llama3.2` is a small model (about 2 GB) that runs on most laptops; a GPU makes it faster. Any other model you have pulled (for example `gemma3` or `qwen2.5`) shows up in MOODI's model list.

Then:

1. Open **My day → AI reflection (optional)**. MOODI checks that Ollama is running and lists your installed models.
2. Leave **Include my project names, notes, ideas, and work progress** ticked for a richer reflection, or untick it to use moods and ratings only. **What the model will read** shows exactly what the model gets.
3. Press **Reflect on my day (on this computer)**. The first run can take a minute while the model loads.

The reflection is saved for that day and added to the daily report, the Markdown export and the **Use AI caption** button on the day card. It is regenerated only when you ask, and it is dropped if you change that day's entries. Nothing runs automatically at 8 PM.

`MOODI_LOCAL_MODEL` sets the default model and `MOODI_OLLAMA_URL` points to a different Ollama address (default `http://127.0.0.1:11434`). Small local models can be less polished than large online ones; read the reflection with that in mind. It is not a diagnosis.

## Local data and backups

- Linux: `${XDG_DATA_HOME:-~/.local/share}/moodi/journal.sqlite3`
- Windows: `%LOCALAPPDATA%\MOODI\journal.sqlite3`
- Settings displays the exact location in a selectable field.

The journal and card renderer work offline and use no analytics. The optional AI reflection runs locally through Ollama; journal data is not sent over the internet. Setup downloads Pillow from PyPI. The database is outside the source folder and archive, so your journal is not included when you share the project. Data is not encrypted. On Linux, the application creates a private data directory and database file. Deleting an individual check-in requires confirmation.

For a restorable backup, **quit MOODI first** and copy `journal.sqlite3` somewhere safe. To restore it, quit MOODI and replace the database in its data folder with your backup. Keep an additional copy before replacing an existing journal.

The earlier browser starter has separate browser storage; its entries are not automatically migrated into the desktop app.

## Development and tests

Python **3.11+**, Tkinter, and the standard library are sufficient. The base journal needs no extra packages when Tk is available. For visual reports and PNG export, use the setup launcher to install Pillow into the project’s `.venv`. The optional AI client uses HTTPS through the Python standard library.

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tests/smoke_gui.py
.venv/bin/python tests/smoke_reports_gui.py
.venv/bin/python tests/smoke_companion_gui.py
.venv/bin/python tests/smoke_walk_gui.py
.venv/bin/python tests/smoke_transparency_gui.py
.venv/bin/python tests/smoke_play_gui.py
.venv/bin/python tests/smoke_quick_update_gui.py
.venv/bin/python tests/smoke_todo_gui.py
.venv/bin/python tests/smoke_words_gui.py
.venv/bin/python tests/smoke_font_gui.py
.venv/bin/python tests/smoke_weekly_gui.py
.venv/bin/python tests/smoke_stay_gui.py
.venv/bin/python tests/smoke_friends_gui.py
.venv/bin/python tests/smoke_update_gui.py
.venv/bin/python tests/smoke_faces_gui.py
.venv/bin/python tests/smoke_assistant_gui.py
.venv/bin/python tests/smoke_reminder_gui.py
.venv/bin/python tests/smoke_set_reminder_gui.py
.venv/bin/python tests/smoke_kiss_gui.py
.venv/bin/python tests/smoke_pointer_play_gui.py
```

The smoke-test commands need a graphical desktop and briefly creates app windows. Both test suites use temporary databases, never your real journal. The GUI smoke test covers character drawing, form submission, journal/details, export, snooze, pause/resume, scheduled check-in, daily-summary prompting, deletion, and companion control visibility.

Use an isolated journal while experimenting:

```bash
python3 main.py --data-dir ./scratch-journal
```

`--no-prompt` skips the initial visit; MOODI remains off-screen until the first scheduled or manually invited visit.

```text
main.py                 launch and startup error handling
moodi/core.py           SQLite storage, validation, summaries, scheduler
moodi/app.py            companion, check-in, settings, journal, exports
moodi/characters.py     animated emotion drawings
start-linux.sh          Linux launcher
start-windows.bat       Windows launcher
tests/                  unit tests and desktop smoke test
```

## Share on GitHub

Create an empty GitHub repository and upload the contents of this extracted folder, including `.gitignore`, source, tests, and documentation. Do not add your journal, exported personal notes, or a scratch data directory. No GitHub repository has been created or published by this project generator.

The original MOODI source is MIT licensed; see [LICENSE](LICENSE). This code does not include third-party character artwork or claim affiliation with a film studio.

## Possible next releases

Custom character packs, a tray icon, editable check-ins, backup import, and packaged Linux/Windows executables. These are future work, not features in this prototype.

Tkinter reference: [Python documentation](https://docs.python.org/3/library/tkinter.html).
