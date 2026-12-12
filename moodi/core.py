"""Local journal and deterministic daily summaries. No network access."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
import json
import os
import sqlite3
import sys
import time

MOODS = {
    'joy': ('Happy', 'Joy', '#f3ca56'),
    'sadness': ('Sad', 'Sadness', '#81b4dc'),
    'anxiety': ('Overwhelmed', 'Anxiety', '#eda369'),
    'anger': ('Frustrated', 'Anger', '#e88085'),
    'fear': ('Worried', 'Fear', '#baa0df'),
    'disgust': ('Fed up', 'Disgust', '#9ac89c'),
    'calm': ('Calm / okay', 'Calm', '#83c9be'),
    'sleepy': ('Sleepy', 'Sleepy', '#aab6e6'),
    'motivated': ('Motivated', 'Spark', '#f590bf'),
    'demotivated': ('Demotivated', 'Slump', '#b9b3c6'),
    'productive': ('Productive', 'Focus', '#c6da6c'),
    'unproductive': ('Unproductive', 'Drift', '#dcc3a0'),
}
DEFAULT_SETTINGS = {
    'interval_minutes': 60,
    'summary_time': '20:00',
    'paused': False,
    'always_on_top': True,
    'last_summary_day': '',
    'appearance': '',
    'surprise_visits': True,
    'stay_on_screen': True,
    'flying_kisses': True,        # a flying kiss with hearts every two hours (0.28)
    'pointer_play': True,         # waves, giggles when tickled and plays catch with the pointer (0.29)
    'last_deadline_day': '',      # the day MOODI last listed the deadlines (first visit of the day)
    'last_due_nudge_day': '',     # the day of the afternoon reminder about what is due today
}
TEXT_FIELDS = ('topic', 'note', 'idea', 'progress')


def data_directory() -> Path:
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'MOODI'
    return Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share')) / 'moodi'


def valid_clock(value: str) -> bool:
    try:
        parsed = datetime.strptime(value, '%H:%M')
        return parsed.strftime('%H:%M') == value
    except (ValueError, TypeError):
        return False


def validate_settings(values: dict) -> dict:
    settings = {**DEFAULT_SETTINGS, **{k: v for k, v in values.items() if k in DEFAULT_SETTINGS}}
    if type(settings['interval_minutes']) is not int or not 5 <= settings['interval_minutes'] <= 240:
        raise ValueError('Choose an interval from 5 to 240 minutes.')
    if not valid_clock(settings['summary_time']):
        raise ValueError('Use a 24-hour summary time such as 20:00.')
    for name in ('paused', 'always_on_top', 'surprise_visits', 'stay_on_screen', 'flying_kisses', 'pointer_play'):
        if type(settings[name]) is not bool:
            raise ValueError(f'{name} must be true or false.')
    for name in ('last_summary_day', 'last_deadline_day', 'last_due_nudge_day'):
        value = settings[name]
        if type(value) is not str:
            raise ValueError(f'{name} must be a date.')
        if value:
            date.fromisoformat(value)
    if type(settings['appearance']) is not str or len(settings['appearance']) > 200:
        raise ValueError('Keep the picture description of you under 200 characters.')
    return settings


class Store:
    def __init__(self, folder: Path | None = None):
        self.folder = Path(folder) if folder is not None else data_directory()
        self.folder.mkdir(parents=True, exist_ok=True)
        if sys.platform != 'win32':
            self.folder.chmod(0o700)
        self.path = self.folder / 'journal.sqlite3'
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                local_day TEXT NOT NULL,
                mood TEXT NOT NULL,
                intensity INTEGER NOT NULL,
                pressure INTEGER NOT NULL,
                topic TEXT NOT NULL,
                note TEXT NOT NULL,
                idea TEXT NOT NULL,
                progress TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS entries_day ON entries(local_day, timestamp);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS ai_reports (
                day TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, result TEXT NOT NULL,
                model TEXT NOT NULL, includes_notes INTEGER NOT NULL, generated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL, done_at TEXT
            );
            PRAGMA user_version = 1;
        ''')
        # Finished tasks that were cleared from the list are kept (hidden) for the weekly report.
        if 'hidden' not in {row[1] for row in self.db.execute('PRAGMA table_info(todos)')}:
            with self.db:
                self.db.execute('ALTER TABLE todos ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0')
        # Words typed in the bubble's quick-update box are marked, so the weekly report can list them apart.
        if 'quick' not in {row[1] for row in self.db.execute('PRAGMA table_info(entries)')}:
            with self.db:
                self.db.execute('ALTER TABLE entries ADD COLUMN quick INTEGER NOT NULL DEFAULT 0')
        # A to-do can have a deadline (0.25): an ISO date, or NULL.
        if 'due' not in {row[1] for row in self.db.execute('PRAGMA table_info(todos)')}:
            with self.db:
                self.db.execute('ALTER TABLE todos ADD COLUMN due TEXT')
        # A deadline can have a time (0.26): '2026-12-12T12:00'. MOODI then reminds an hour
        # before (reminded_at) and keeps how the user said it was going (status).
        columns = {row[1] for row in self.db.execute('PRAGMA table_info(todos)')}
        for name in ('reminded_at', 'status'):
            if name not in columns:
                with self.db:
                    self.db.execute(f'ALTER TABLE todos ADD COLUMN {name} TEXT')
        # Reminders the user asked for (0.27): "remind me in 5 minutes", "make sure I submitted
        # at the deadline". kind is 'remind' or 'check'; at is local time, 'YYYY-MM-DDTHH:MM:SS'.
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, todo_id INTEGER, '
                            'text TEXT NOT NULL, kind TEXT NOT NULL, at TEXT NOT NULL, created_at TEXT NOT NULL, done_at TEXT)')
        if sys.platform != 'win32':
            self.path.chmod(0o600)

    def close(self):
        self.db.close()

    def settings(self) -> dict:
        values = {r['key']: json.loads(r['value']) for r in self.db.execute('SELECT * FROM settings')}
        return validate_settings(values)

    def save_settings(self, values: dict):
        values = validate_settings({**self.settings(), **values})
        with self.db:
            self.db.executemany('INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)',
                                [(k, json.dumps(v)) for k, v in values.items()])

    def add(self, *, mood: str, intensity: int, pressure: int, topic='', note='', idea='', progress='',
            when: datetime | None = None, quick: bool = False) -> int:
        if mood not in MOODS:
            raise ValueError('Please choose a feeling.')
        if type(intensity) is not int or not 1 <= intensity <= 5:
            raise ValueError('Intensity must be from 1 to 5.')
        if type(pressure) is not int or not 0 <= pressure <= 5:
            raise ValueError('Pressure must be from 0 to 5.')
        values = dict(topic=topic, note=note, idea=idea, progress=progress)
        for key, value in values.items():
            if not isinstance(value, str) or len(value) > (160 if key == 'topic' else 10000):
                raise ValueError(f'{key.capitalize()} is too long.')
            values[key] = value.strip()
        now = when or datetime.now().astimezone()
        with self.db:
            cursor = self.db.execute('''INSERT INTO entries
                (timestamp,local_day,mood,intensity,pressure,topic,note,idea,progress,quick)
                VALUES (?,?,?,?,?,?,?,?,?,?)''',
                (now.isoformat(), now.date().isoformat(), mood, intensity, pressure,
                 *(values[k] for k in TEXT_FIELDS), int(bool(quick) and bool(values['note']))))
            self.db.execute('DELETE FROM ai_reports WHERE day=?', (now.date().isoformat(),))
        return cursor.lastrowid

    def entries(self, day: str, with_quick: bool = False) -> list[dict]:
        date.fromisoformat(day)
        rows = [dict(r) for r in self.db.execute(
            'SELECT * FROM entries WHERE local_day=? ORDER BY timestamp,id', (day,))]
        if not with_quick:              # keeps saved reflections matched to their day
            for row in rows:
                row.pop('quick', None)
        return rows

    def days(self) -> list[str]:
        return [r[0] for r in self.db.execute('SELECT DISTINCT local_day FROM entries ORDER BY local_day DESC')]

    def latest(self) -> dict | None:
        row = self.db.execute('SELECT * FROM entries ORDER BY id DESC LIMIT 1').fetchone()
        return dict(row) if row else None

    def delete(self, entry_id: int):
        with self.db:
            self.db.execute('DELETE FROM ai_reports WHERE day IN (SELECT local_day FROM entries WHERE id=?)', (entry_id,))
            self.db.execute('DELETE FROM entries WHERE id=?', (entry_id,))

    # ---- to-do list -------------------------------------------------------------
    @staticmethod
    def _task_text(text):
        if not isinstance(text, str) or not text.strip():
            raise ValueError('Write the task first.')
        text = ' '.join(text.split())
        if len(text) > 200:
            raise ValueError('Keep a task under 200 characters.')
        return text

    @staticmethod
    def _due(due):
        """A deadline as stored: '2026-12-12' for a day, '2026-12-12T12:00' for a day and a time."""
        if due in (None, ''):
            return None
        if isinstance(due, datetime):
            if due.tzinfo is not None:
                due = due.astimezone().replace(tzinfo=None)
            return due.strftime('%Y-%m-%dT%H:%M')
        if isinstance(due, date):
            return due.isoformat()
        text = str(due).strip()
        if 'T' in text or ' ' in text:
            return Store._due(datetime.fromisoformat(text.replace(' ', 'T')))
        return date.fromisoformat(text).isoformat()

    def add_todo(self, text: str, when: datetime | None = None, due=None) -> int:
        text = self._task_text(text)
        with self.db:
            cursor = self.db.execute('INSERT INTO todos(text,created_at,due) VALUES (?,?,?)',
                                     (text, (when or datetime.now().astimezone()).isoformat(), self._due(due)))
        return cursor.lastrowid

    def update_todo(self, todo_id: int, text: str, due=None):
        """Change a task's words and its deadline (None or '' takes the deadline away)."""
        text = self._task_text(text)
        with self.db:
            due = self._due(due)
            # A new deadline gets its own reminder.
            self.db.execute('UPDATE todos SET reminded_at=NULL, status=NULL WHERE id=? AND due IS NOT ?', (todo_id, due))
            row = self.db.execute('SELECT due IS NOT ? FROM todos WHERE id=?', (due, todo_id)).fetchone()
            if due and row is not None and row[0] == 1:
                # "Make sure I submitted at the deadline" follows the deadline when it moves.
                at = due if 'T' in due else due + 'T18:00'
                self.db.execute("UPDATE reminders SET at=? WHERE todo_id=? AND kind='check' AND done_at IS NULL",
                                (at + (':00' if len(at) == 16 else ''), todo_id))
            changed = self.db.execute('UPDATE todos SET text=?, due=? WHERE id=?', (text, due, todo_id)).rowcount
        if not changed:
            raise ValueError('That task is no longer on the list.')

    def deadlines(self, today: date | None = None, days: int = 3) -> list[dict]:
        """Open tasks due within `days` days of today, overdue ones included, soonest first."""
        today = today or datetime.now().astimezone().date()
        last = (today + timedelta(days=days)).isoformat()
        return [dict(r, done=False) for r in self.db.execute(
            'SELECT * FROM todos WHERE done_at IS NULL AND due IS NOT NULL AND substr(due,1,10)<=? ORDER BY due,id', (last,))]

    @staticmethod
    def remind_time(task, before_minutes: int = 60):
        """When MOODI should check in about a task with a time: an hour before it is due.

        A task written down less than an hour before its deadline is checked on halfway
        there; with less than ten minutes to go there is no reminder at all."""
        due = task.get('due') or ''
        if 'T' not in due:
            return None
        due = datetime.fromisoformat(due)
        created = datetime.fromisoformat(task['created_at']).astimezone().replace(tzinfo=None)
        moment = due - timedelta(minutes=before_minutes)
        if created > moment:
            if due - created < timedelta(minutes=10):
                return None
            moment = created + (due - created) / 2
        return moment

    def due_soon(self, now: datetime | None = None, before_minutes: int = 60) -> list[dict]:
        """Open tasks with a time whose reminder is due now and not yet given (their deadline still ahead)."""
        now = (now or datetime.now().astimezone()).astimezone().replace(tzinfo=None) if (now is None or now.tzinfo) \
            else now
        found = []
        for row in self.db.execute("SELECT * FROM todos WHERE done_at IS NULL AND reminded_at IS NULL AND due LIKE '%T%' "
                                   "ORDER BY due,id"):
            task = dict(row, done=False)
            moment = self.remind_time(task, before_minutes)
            if moment and moment <= now < datetime.fromisoformat(task['due']):
                found.append(task)
        return found

    # ---- reminders the user asked for -------------------------------------------------
    @staticmethod
    def _local(when: datetime) -> str:
        if when.tzinfo is not None:
            when = when.astimezone().replace(tzinfo=None)
        return when.replace(microsecond=0).isoformat(timespec='seconds')

    def add_reminder(self, text: str, at: datetime, kind: str = 'remind', todo_id: int | None = None) -> int:
        if kind not in ('remind', 'check'):
            raise ValueError('Unknown kind of reminder.')
        text = ' '.join(str(text or 'Your reminder').split())[:200] or 'Your reminder'
        with self.db:
            return self.db.execute('INSERT INTO reminders(todo_id,text,kind,at,created_at) VALUES (?,?,?,?,?)',
                                   (todo_id, text, kind, self._local(at), datetime.now().astimezone().isoformat())).lastrowid

    def due_reminders(self, now: datetime | None = None) -> list[dict]:
        """Reminders whose time has come and that were not given yet, earliest first."""
        now = self._local(now or datetime.now().astimezone())
        return [dict(r) for r in self.db.execute(
            'SELECT * FROM reminders WHERE done_at IS NULL AND at<=? ORDER BY at,id', (now,))]

    def pending_reminders(self) -> list[dict]:
        return [dict(r) for r in self.db.execute('SELECT * FROM reminders WHERE done_at IS NULL ORDER BY at,id')]

    def finish_reminder(self, reminder_id: int, when: datetime | None = None):
        with self.db:
            self.db.execute('UPDATE reminders SET done_at=? WHERE id=?',
                            ((when or datetime.now().astimezone()).isoformat(), reminder_id))

    def todo(self, todo_id: int) -> dict | None:
        row = self.db.execute('SELECT * FROM todos WHERE id=?', (todo_id,)).fetchone()
        return dict(row, done=row['done_at'] is not None) if row else None

    def mark_reminded(self, todo_id: int, when: datetime | None = None):
        with self.db:
            self.db.execute('UPDATE todos SET reminded_at=? WHERE id=?',
                            ((when or datetime.now().astimezone()).isoformat(), todo_id))

    def set_todo_status(self, todo_id: int, status: str | None):
        """How the user said a task is going ('on track', 'running behind'), shown under it in the list."""
        if status is not None and (not isinstance(status, str) or len(status) > 40):
            raise ValueError('Keep the status short.')
        with self.db:
            self.db.execute('UPDATE todos SET status=? WHERE id=?', (status, todo_id))

    def set_todo_done(self, todo_id: int, done: bool = True, when: datetime | None = None):
        stamp = (when or datetime.now().astimezone()).isoformat() if done else None
        with self.db:
            self.db.execute('UPDATE todos SET done_at=? WHERE id=?', (stamp, todo_id))

    def delete_todo(self, todo_id: int):
        with self.db:
            self.db.execute('DELETE FROM todos WHERE id=?', (todo_id,))
            self.db.execute('DELETE FROM reminders WHERE todo_id=? AND done_at IS NULL', (todo_id,))

    def clear_done_todos(self) -> int:
        """Take finished tasks off the to-do list. They stay in the journal, so the
        weekly report can still show what was done."""
        with self.db:
            return self.db.execute('UPDATE todos SET hidden=1 WHERE done_at IS NOT NULL AND hidden=0').rowcount

    def todos_done(self, day: str, include_cleared: bool = True) -> list[dict]:
        """Tasks ticked off on that day, in the order they were finished."""
        return [dict(r, done=True) for r in self.db.execute(
            'SELECT * FROM todos WHERE substr(done_at,1,10)=? AND (hidden=0 OR ?) ORDER BY done_at,id',
            (day, int(include_cleared)))]

    def week_report(self, any_day: str | None = None) -> dict:
        """The week (Monday to Sunday) that contains any_day. For each day: the tasks
        finished, the work progress and brainstorming ideas written at check-ins, and a
        summary of how the day felt (followed by the notes written about the feelings,
        quick updates included). Also the tasks still open, for planning the next week."""
        chosen = date.fromisoformat(any_day) if any_day else datetime.now().astimezone().date()
        monday = chosen - timedelta(days=chosen.weekday())
        days = []
        for offset in range(7):
            day = (monday + timedelta(days=offset)).isoformat()
            rows = self.entries(day)
            head = lambda e: entry_time(e) + (f" · {e['topic']}" if e['topic'] else '')
            overall = [{'head': '', 'text': feeling_summary(rows)}] if rows else []
            overall += [{'head': entry_time(e), 'text': shorten(e['note'])} for e in rows if e['note']]
            days.append({'day': day, 'tasks': [t['text'] for t in self.todos_done(day)],
                         'progress': [{'head': head(e), 'text': e['progress']} for e in rows if e['progress']],
                         'ideas': [{'head': head(e), 'text': e['idea']} for e in rows if e['idea']],
                         'overall': overall})
        waiting = [r['text'] for r in self.db.execute('SELECT text FROM todos WHERE done_at IS NULL ORDER BY id')]
        return {'start': monday.isoformat(), 'end': (monday + timedelta(days=6)).isoformat(), 'days': days,
                'total': sum(len(d['tasks']) for d in days), 'open': waiting}

    def todos(self, day: str | None = None) -> list[dict]:
        """The list to show: every open task (oldest first), then the ones finished today.

        Open tasks stay on the list from day to day until they are ticked or removed."""
        day = day or datetime.now().astimezone().date().isoformat()
        waiting = [dict(r, done=False) for r in self.db.execute('SELECT * FROM todos WHERE done_at IS NULL ORDER BY id')]
        return waiting + self.todos_done(day, include_cleared=False)

    def picture_path(self, day):
        """Where the painted picture of a day is kept (inside the private data folder)."""
        date.fromisoformat(day)
        folder = self.folder / 'pictures'
        folder.mkdir(exist_ok=True)
        if sys.platform != 'win32':
            folder.chmod(0o700)
        return folder / f'moodi-picture-{day}.png'

    def save_reflection(self, day, fingerprint, result, model, includes_notes):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO ai_reports VALUES (?,?,?,?,?,?)',
                (day, fingerprint, json.dumps(result, ensure_ascii=False), model, int(includes_notes),
                 datetime.now().astimezone().isoformat()))

    def reflection(self, day, fingerprint):
        row = self.db.execute('SELECT * FROM ai_reports WHERE day=? AND fingerprint=?', (day, fingerprint)).fetchone()
        if not row:
            return None
        report = dict(row)
        report['result'] = json.loads(report['result'])
        report['includes_notes'] = bool(report['includes_notes'])
        return report

    def backup(self) -> dict:
        return {'app': 'MOODI desktop', 'version': 1,
                'exported_at': datetime.now().astimezone().isoformat(),
                'entries': [dict(r) for r in self.db.execute('SELECT * FROM entries ORDER BY id')],
                'ai_reports': [dict(r) for r in self.db.execute('SELECT * FROM ai_reports ORDER BY day')],
                'todos': [dict(r) for r in self.db.execute('SELECT * FROM todos ORDER BY id')],
                'settings': self.settings()}


def entry_time(entry: dict) -> str:
    return datetime.fromisoformat(entry['timestamp']).strftime('%H:%M')


def daily_summary(day: str, entries: list[dict], tasks: list[dict] | None = None) -> str:
    title = f"# MOODI · {date.fromisoformat(day).strftime('%A, %d %B %Y')}"
    lines = [title, '', 'A reflection of your check-ins, ideas, and work. Only what you logged is included.', '']
    finished = ['## Tasks finished', ''] + [f"- [x] {t['text']}" for t in tasks] + [''] if tasks else []
    if not entries:
        return '\n'.join(lines + ['No check-ins recorded for this day. Your first moment can be small.', ''] + finished)
    counts = Counter(e['mood'] for e in entries)
    pressure = [e['pressure'] for e in entries]
    avg = sum(pressure) / len(pressure)
    lines += ['## Day at a glance', '', f'- Check-ins: {len(entries)}',
              '- Feelings: ' + ', '.join(f'{MOODS[k][0]} ({n})' for k, n in counts.most_common()),
              f'- Reported pressure: average {avg:.1f}/5; range {min(pressure)}–{max(pressure)}/5.',
              f"- First → last feeling: {MOODS[entries[0]['mood']][0]} → {MOODS[entries[-1]['mood']][0]}.",
              '- Intensity describes how strongly you felt an emotion; it is separate from pressure.', '']
    high = [e for e in entries if e['pressure'] >= 4]
    lines += ['## Pressure moments', '']
    if high:
        lines += [f"- {entry_time(e)} · {e['topic'] or 'General'} · {MOODS[e['mood']][0]} · pressure {e['pressure']}/5"
                  + (f"\n  {e['note']}" if e['note'] else '') for e in high]
    else:
        lines += ['No check-ins with pressure rated 4 or 5.']
    topics = defaultdict(list)
    for e in entries:
        topics[e['topic'] or 'General'].append(e)
    lines += ['', '## Feelings by project or issue', '']
    for topic, rows in topics.items():
        lines += [f'### {topic}', '']
        lines += [f"- {entry_time(e)} · {MOODS[e['mood']][0]} (intensity {e['intensity']}/5), pressure {e['pressure']}/5"
                  + (f"\n  {e['note']}" if e['note'] else '') for e in rows]
        lines.append('')
    for heading, field in (('Brainstorming ideas', 'idea'), ('Work progress', 'progress')):
        lines += [f'## {heading}', '']
        matching = [e for e in entries if e[field]]
        lines += [f"- {entry_time(e)} · {e['topic'] or 'General'}\n  {e[field]}" for e in matching] or ['Nothing recorded.']
        lines.append('')
    lines += finished
    lines += ['## Full timeline', '']
    for e in entries:
        lines += [f"### {entry_time(e)} · {MOODS[e['mood']][0]} · {e['topic'] or 'General'}",
                  f"Intensity {e['intensity']}/5 · pressure {e['pressure']}/5", '']
        for key, label in (('note', 'Feeling / context'), ('idea', 'Idea'), ('progress', 'Progress')):
            if e[key]:
                lines += [f'{label}: {e[key]}', '']
    lines += ['---', 'These are self-reported snapshots, not a measure or diagnosis of mental health.', '']
    return '\n'.join(lines)


def week_title(report: dict) -> str:
    first, last = date.fromisoformat(report['start']), date.fromisoformat(report['end'])
    if first.month == last.month:
        return f"{first.day} to {last.day} {last.strftime('%B %Y')}"
    if first.year == last.year:
        return f"{first.day} {first.strftime('%B')} to {last.day} {last.strftime('%B %Y')}"
    return f"{first.day} {first.strftime('%B %Y')} to {last.day} {last.strftime('%B %Y')}"


WEEK_SECTIONS = (('progress', 'Work progress'), ('ideas', 'Brainstorming ideas'), ('overall', 'How did I feel overall that day'))


def shorten(text: str, limit: int = 160) -> str:
    text = ' '.join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(' ', 1)[0] + '…'


def feeling_summary(entries: list[dict]) -> str:
    """A few plain sentences about how one day felt, from its check-ins only."""
    if not entries:
        return ''
    word = lambda mood: MOODS[mood][0].split(' / ')[0].lower()      # 'Calm / okay' reads as 'calm'
    names = [word(e['mood']) for e in entries]
    counts = Counter(names)
    total = len(names)
    listed = lambda items: items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]
    if total == 1:
        parts = [f'Felt {names[0]} at the one check-in.']
    elif len(counts) == 1:
        parts = [f'Felt {names[0]} all day ({total} check-ins).']
    else:
        (top, most), (_, second) = counts.most_common(2)
        others = [name for name in dict.fromkeys(names) if name != top]
        if most > second:
            parts = [f'Mostly {top} ({most} of {total} check-ins), and also {listed(others)}.']
        else:
            parts = [f'A mixed day: {listed(list(dict.fromkeys(names)))}.']
        if names[0] != names[-1]:
            parts.append(f'It began {names[0]} and ended {names[-1]}.')
    pressure = [e['pressure'] for e in entries]
    average = sum(pressure) / total
    level = 'low' if average < 1.5 else 'moderate' if average < 3 else 'high' if average < 4 else 'very high'
    if total == 1:
        parts.append(f'Pressure was {pressure[0]} out of 5.')
    else:
        peak = max(entries, key=lambda e: e['pressure'])
        parts.append(f'Pressure was {level} (average {average:.1f} out of 5'
                     + (f", highest {peak['pressure']} at {entry_time(peak)})." if max(pressure) > min(pressure) else ').'))
    strong = [e for e in entries if e['intensity'] >= 4]
    if strong:
        first = strong[0]
        parts.append(f"The strongest feeling was {word(first['mood'])} at {entry_time(first)}.")
    return ' '.join(parts)


def weekly_markdown(report: dict) -> str:
    """The weekly report as a Markdown table: one column per day, one finished task per line."""
    days = [date.fromisoformat(d['day']) for d in report['days']]
    cell = lambda text: text.replace('|', '/').replace('\n', ' ')
    lines = [f"# MOODI · Weekly report · {week_title(report)}", '',
             f"Tasks finished this week: {report['total']}", '',
             '| ' + ' | '.join(f"{d.strftime('%A')} {d.day}" for d in days) + ' |',
             '|' + ' --- |'*7]
    rows = max((len(d['tasks']) for d in report['days']), default=0)
    if not rows:
        lines.append('|' + ' |'*7)
    for index in range(rows):
        lines.append('| ' + ' | '.join(cell(d['tasks'][index]) if index < len(d['tasks']) else ''
                                       for d in report['days']) + ' |')
    for key, title in WEEK_SECTIONS:
        lines += ['', f'## {title}', '', '| ' + ' | '.join(f"{d.strftime('%A')} {d.day}" for d in days) + ' |',
                  '|' + ' --- |'*7,
                  '| ' + ' | '.join('<br>'.join((f"**{cell(item['head'])}** " if item['head'] else '') + cell(item['text'])
                                              for item in d[key]) for d in report['days']) + ' |']
    lines += ['', '## Still open for next week', '']
    lines += [f'- [ ] {text}' for text in report['open']] or ['Nothing left open.']
    return '\n'.join(lines) + '\n'


class Schedule:
    """One outstanding reminder; monotonic intervals prevent clock-change bursts."""
    def __init__(self, interval_minutes=60, now=None):
        self.interval_minutes = interval_minutes
        self.next_due = (time.monotonic() if now is None else now) + interval_minutes * 60

    def reset(self, minutes=None, now=None):
        self.next_due = (time.monotonic() if now is None else now) + (
            self.interval_minutes if minutes is None else minutes) * 60

    def due(self, now=None) -> bool:
        return (time.monotonic() if now is None else now) >= self.next_due

    def remaining(self, now=None) -> int:
        return max(0, int(self.next_due - (time.monotonic() if now is None else now)))

    @staticmethod
    def summary_due(settings, now: datetime) -> bool:
        return (not settings['paused'] and now.strftime('%H:%M') >= settings['summary_time']
                and settings['last_summary_day'] != now.date().isoformat())
