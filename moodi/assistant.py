"""MOODI as a small personal assistant (0.25): reading deadlines out of plain words,
sorting a quick update into the right parts of the journal, and answering questions
about what you told MOODI. Everything runs on this computer; nothing is sent anywhere.
"""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

WEEKDAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
WEEKDAY_SHORT = {name[:3]: i for i, name in enumerate(WEEKDAYS)}
WEEKDAY_SHORT.update({'tue': 1, 'tues': 1, 'wed': 2, 'thu': 3, 'thur': 3, 'thurs': 3})
MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september',
          'october', 'november', 'december']
MONTH_SHORT = {name[:3]: i + 1 for i, name in enumerate(MONTHS)}
MONTH_SHORT['sept'] = 9
NUMBER_WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8,
                'nine': 9, 'ten': 10, 'a': 1, 'an': 1, 'a couple of': 2, 'couple of': 2}

_MONTH = r'(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)'
_DAY = r'(\d{1,2})(?:st|nd|rd|th)?'
_WEEKDAY = r'(mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)'


def _month_number(word):
    return MONTH_SHORT[word.lower()[:4] if word.lower().startswith('sept') else word.lower()[:3]]


def _future(day, month, today, year=None):
    """The next date with this day and month (this year, or next year if it has passed)."""
    try:
        when = date(year or today.year, month, day)
    except ValueError:
        return None
    if year is None and when < today - timedelta(days=1):
        try:
            when = date(today.year + 1, month, day)
        except ValueError:
            return None
    return when


def find_date(text, today=None):
    """The deadline mentioned in a sentence, if any: (date, the words that said it) or (None, '').

    Understands words like today, tonight, tomorrow, the day after tomorrow, Friday, by
    next Monday, this weekend, next week, end of the week / month, in 3 days, in two
    weeks, 15 Dec, December 15th, 15/12, 15/12/2026 (day first) and 2026-12-15."""
    today = today or datetime.now().astimezone().date()
    low = text.lower()
    candidates = []

    def add(match, when):
        if when:
            candidates.append((match.start(), when, match.group(0).strip()))

    for m in re.finditer(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', low):
        try:
            add(m, date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass
    for m in re.finditer(r'\b(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?\b', low):
        if re.match(r'\d+\.\d+$', m.group(0)) and not re.search(r'\b(by|on|due|until|till|before|deadline)\s*$', low[:m.start()]):
            continue                                            # 3.5 is a number, not a date
        year = m.group(3)
        year = (2000 + int(year) if len(year) == 2 else int(year)) if year else None
        add(m, _future(int(m.group(1)), int(m.group(2)), today, year))
    for m in re.finditer(r'\b' + _DAY + r'(?:\s+of)?\s+' + _MONTH + r'\b(?:,?\s+(\d{4}))?', low):
        add(m, _future(int(m.group(1)), _month_number(m.group(2)), today, int(m.group(3)) if m.group(3) else None))
    for m in re.finditer(r'\b' + _MONTH + r'\s+' + _DAY + r'\b(?:,?\s+(\d{4}))?', low):
        add(m, _future(int(m.group(2)), _month_number(m.group(1)), today, int(m.group(3)) if m.group(3) else None))
    for m in re.finditer(r'\b(the\s+)?day after tomorrow\b', low):
        add(m, today + timedelta(days=2))
    for m in re.finditer(r'\b(today|tonight|this evening|this afternoon|this morning|eod|end of (?:the )?day)\b', low):
        add(m, today)
    for m in re.finditer(r'\b(tomorrow|tmrw|tmr)\b', low):
        if not low[max(0, m.start() - 10):m.start()].endswith('after '):
            add(m, today + timedelta(days=1))
    for m in re.finditer(r'\bin\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten|a couple of|a|an)\s+(day|week|month)s?\b', low):
        n = m.group(1)
        n = int(n) if n.isdigit() else NUMBER_WORDS[n]
        unit = m.group(2)
        add(m, today + timedelta(days=n * (1 if unit == 'day' else 7 if unit == 'week' else 30)))
    for m in re.finditer(r'\b(?:by\s+|before\s+)?(?:the\s+)?end of (?:the |this )?(week|month)\b', low):
        if m.group(1) == 'week':
            add(m, today + timedelta(days=(4 - today.weekday()) % 7))
        else:
            following = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
            add(m, following - timedelta(days=1))
    for m in re.finditer(r'\bnext week\b', low):
        if not re.search(_WEEKDAY + r'\s*$', low[:m.start()].strip()):
            add(m, today + timedelta(days=7 - today.weekday()))
    for m in re.finditer(r'\b(this|the)\s+weekend\b', low):
        add(m, today + timedelta(days=(5 - today.weekday()) % 7))
    for m in re.finditer(r'\b(?:(next|this|coming)\s+)?' + _WEEKDAY + r'\b(\s+next week)?', low):
        word = m.group(2)
        target = WEEKDAY_SHORT.get(word[:4], WEEKDAY_SHORT.get(word[:3]))
        if m.group(1) == 'next' or m.group(3):
            # "next Friday" and "Friday next week": that day in the coming Monday-to-Sunday week.
            add(m, today + timedelta(days=7 - today.weekday() + target))
        else:
            # "Friday", "this Friday", "by Friday": the next one (today, if today is Friday).
            add(m, today + timedelta(days=(target - today.weekday()) % 7))
    if not candidates:
        return None, ''
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1], candidates[0][2]


# ---- times: "at 12:00 pm", "by 5pm", "noon", "in 2 hours" ---------------------------------------
_AMPM = r'(a\.?\s?m\.?|p\.?\s?m\.?)(?![a-z])'
_TIME_WORDS = r'(at|by|before|until|till|around|from|for|due|deadline)'


def _clock(hour, minute, ampm, low, end):
    """An hour and minute as a time of day, reading am/pm or the words around it."""
    if minute > 59 or hour > 24:
        return None
    if ampm:
        pm = ampm.startswith('p')
        if hour > 12 or hour == 0:
            return None
        hour = hour % 12 + (12 if pm else 0)
    elif hour < 12:
        after = low[end:end + 25]
        if re.match(r'\s*(in the\s+)?(evening|afternoon|tonight)', after) or re.search(r'\b(tonight|this evening|this afternoon)\b', low):
            hour += 12
        elif re.match(r'\s*(in the\s+)?morning', after) or re.search(r'\bthis morning\b', low):
            pass
        elif 1 <= hour <= 7:
            hour += 12                                              # "at 5" is five in the afternoon
    if hour == 24:
        hour, minute = 23, 59
    return time(hour, minute)


def find_time(text, now=None):
    """The time of day in a sentence: (time, words) or (timedelta, words) for "in 2 hours", or (None, '')."""
    low = text.lower()
    found = []
    for m in re.finditer(r'\b(\d{1,2})([:.])(\d{2})\s*' + '(?:' + _AMPM + ')?', low):
        if m.group(2) == '.' and not m.group(4) and not re.search(r'\b' + _TIME_WORDS + r'\s*$', low[:m.start()]):
            continue                                                # 12.30 needs "at" or pm to be a time
        if low[m.end():m.end() + 1] in ('/', '.') and low[m.end() + 1:m.end() + 2].isdigit():
            continue                                                # 12.10.2026 is a date
        when = _clock(int(m.group(1)), int(m.group(3)), m.group(4), low, m.end())
        if when:
            found.append((m.start(), when, m.group(0).strip()))
    for m in re.finditer(r'\b(\d{1,2})\s*' + _AMPM, low):
        when = _clock(int(m.group(1)), 0, m.group(2), low, m.end())
        if when:
            found.append((m.start(), when, m.group(0).strip()))
    for m in re.finditer(r'\b(noon|midday|midnight)\b', low):
        found.append((m.start(), time(12, 0) if m.group(1) != 'midnight' else time(23, 59), m.group(0)))
    for m in re.finditer(r"\b" + _TIME_WORDS + r"\s+(\d{1,2})(\s*o'?clock)?(?=\s*($|[,.!?;)](?!\d)|(today|tomorrow|tonight|this|next|on|and|then|so|or|in the|please|to|for|mon|tue|wed|thu|fri|sat|sun)))", low):
        if not any(m.start() <= start <= m.end() for start, _, _ in found):
            when = _clock(int(m.group(2)), 0, None, low, m.end())
            if when:
                found.append((m.start(2), when, m.group(0).strip()))
    for m in re.finditer(r'\bin\s+(half an? hour|(\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten)\s*'
                         r'(hours?|hrs?|h|minutes?|mins?)\b)', low):
        if m.group(1).startswith('half'):
            delta = timedelta(minutes=30)
        else:
            n = m.group(2)
            n = int(n) if n.isdigit() else NUMBER_WORDS[n]
            delta = timedelta(hours=n) if m.group(3).startswith('h') else timedelta(minutes=n)
        found.append((m.start(), delta, m.group(0)))
    if not found:
        return None, ''
    found.sort(key=lambda item: item[0])
    return found[0][1], found[0][2]


def find_due(text, now=None):
    """A deadline with its time if one is given: a date, a datetime (local, no zone) or None, and the words.

    "Report today at 12:00 pm" gives today 12:00; "by 5pm" gives today 17:00 (tomorrow if
    that has passed); "in 2 hours" counts from now; "Friday" stays a whole day."""
    now = now or datetime.now().astimezone()
    now = now.replace(tzinfo=None, second=0, microsecond=0)
    day, day_words = find_date(text, now.date())
    clock, clock_words = find_time(text, now)
    if isinstance(clock, timedelta):
        return now + clock, clock_words
    if clock is not None:
        if day is None:
            day = now.date() if clock > now.time() else now.date() + timedelta(days=1)
        return datetime.combine(day, clock), ' '.join(w for w in (day_words, clock_words) if w)
    return day, day_words


def parse_due(due):
    """(date, time or None) from a stored deadline: '2026-12-12' or '2026-12-12T12:00'."""
    if due in (None, ''):
        return None, None
    if isinstance(due, datetime):
        return due.date(), due.time().replace(second=0, microsecond=0)
    if isinstance(due, date):
        return due, None
    text = str(due)
    if 'T' in text or ' ' in text.strip():
        when = datetime.fromisoformat(text.replace(' ', 'T'))
        return when.date(), when.time().replace(second=0, microsecond=0)
    return date.fromisoformat(text), None


def due_datetime(due):
    """The moment a deadline falls: its time, or the end of its day."""
    day, clock = parse_due(due)
    if day is None:
        return None
    return datetime.combine(day, clock or time(23, 59))


def is_overdue(due, now=None):
    if not due:
        return False
    now = (now or datetime.now().astimezone()).replace(tzinfo=None)
    day, clock = parse_due(due)
    return datetime.combine(day, clock) < now if clock else day < now.date()


def fmt_clock(clock):
    return f'{clock.hour % 12 or 12}:{clock.minute:02d} {"pm" if clock.hour >= 12 else "am"}'


def describe_due(when, today=None, now=None):
    """'today', 'today at 12:00 pm', 'tomorrow', 'Friday', '15 Dec' or 'overdue since 9 Dec' for a deadline."""
    if when in (None, ''):
        return ''
    day, clock = parse_due(when)
    real = (now or datetime.now().astimezone()).replace(tzinfo=None)
    today = today or real.date()
    if now is None and today != real.date():
        real = datetime.combine(today, time(0, 0))                 # a chosen "today" (tests, reports)
    at = f' at {fmt_clock(clock)}' if clock else ''
    days = (day - today).days
    if days < 0:
        return f'overdue since {day.day} {day.strftime("%b")}'
    if days == 0:
        if clock and datetime.combine(day, clock) < real:
            return f'overdue since {fmt_clock(clock)}'
        return 'today' + at
    if days == 1:
        return 'tomorrow' + at
    if days < 7:
        return day.strftime('%A') + at
    return f'{day.day} {day.strftime("%b")}' + (f' {day.year}' if day.year != today.year else '') + at


# ---- sorting a quick update ----------------------------------------------------------------
TASK_WORDS = (r"need to|needs to|have to|has to|got to|gotta|must(?!n)|should(?!n)|todo|to-do|to do:|remember to|don'?t forget|"
              r"do not forget|remind me|deadline|due\b|submit|hand in|turn in|send|email|e-mail|call|phone|book|"
              r"buy|pay|prepare|schedule|register|apply|renew|return|reply to|write back|follow up|meet|meeting with|"
              r"appointment|finish|complete|review|print|upload|sign|fill in|fill out|pick up|collect|plan")
TASK_START = (r"(submit|send|email|e-mail|call|phone|book|buy|pay|prepare|schedule|register|apply|renew|return|"
              r"reply|write|follow|finish|complete|review|print|upload|sign|fill|pick|collect|plan|read|check|"
              r"ask|tell|update|fix|clean|organi[sz]e|draft|make|get|do|start|contact|message|text|order|"
              r"remind|arrange|confirm|cancel|attend|go)\b")
PROGRESS_WORDS = (r"finished|completed|done with|got .{1,40} done|i did|did the|wrote|have written|submitted|sent|fixed|"
                  r"solved|made progress|progressed|worked on|working on|managed to|drafted|reviewed|analy[sz]ed|ran |"
                  r"implemented|tested|published|presented|uploaded|read |cleaned|organi[sz]ed|updated|started|"
                  r"progress:|milestone|got through|wrapped up|handed in")
IDEA_WORDS = (r"\bidea\b|ideas:|what if|maybe i could|maybe we could|i could try|we could|could try|it would be (nice|cool|great)|"
              r"brainstorm|how about|i wonder|might be worth|thinking of|thinking about trying|"
              r"new approach|possible approach|could be interesting|perhaps")
QUESTION_START = (r"(did i|have i|had i|do i|was i|am i|what|when|where|which|who|how|why|is there|are there|"
                  r"is my|are my|tell me|show me|remind me what|any )\b")
LABELS = {'task': 'to-do', 'progress': 'work progress', 'idea': 'idea', 'note': 'note', 'topic': 'topic'}


def is_question(text):
    text = text.strip()
    if not text:
        return False
    low = text.lower()
    if low.endswith('?'):
        return True
    return bool(re.match(r'(moodi[,:]?\s+)?' + QUESTION_START, low)) and not re.match(
        r'(what|when|how|where)\b.*\b(was|were|is|are)\b.*[.!]$', low) and len(low.split()) <= 25 and \
        not re.match(r'how (i|we) ', low)


def split_sentences(text):
    parts = []
    for line in re.split(r'[\n;]+', text):
        line = line.strip(' \t-*•')
        if not line:
            continue
        for piece in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', line):
            piece = piece.strip()
            if piece:
                parts.append(piece)
    return parts


def classify(sentence):
    """What one sentence is: 'task', 'progress', 'idea' or 'note' (feelings and context)."""
    low = sentence.lower().strip()
    explicit = re.match(r'(todo|to-do|to do|task|deadline|reminder|idea|ideas|progress|done|note|feeling)\s*[:\-]', low)
    if explicit:
        word = explicit.group(1)
        return ('task' if word in ('todo', 'to-do', 'to do', 'task', 'deadline', 'reminder') else
                'idea' if word.startswith('idea') else 'progress' if word in ('progress', 'done') else 'note')
    if re.search(IDEA_WORDS, low):
        return 'idea'
    progress = re.search(PROGRESS_WORDS, low)
    task = re.search(r'\b(' + TASK_WORDS + r')', low) or re.match(TASK_START, low)
    when, _ = find_date(sentence)
    if not when:
        when = find_time(sentence)[0]
    if progress and not re.search(r"\b(need to|have to|must|should|remember to|don'?t forget|by\b|before\b|due\b|deadline)", low):
        if re.search(r'\b(i|we)\s+(have\s+)?(finished|completed|wrote|sent|submitted|fixed|did|drafted|reviewed|'
                     r'presented|uploaded|managed|started|worked|got)', low) or re.match(PROGRESS_WORDS, low) \
                or re.search(r'\b(finished|completed|done|submitted|sent)\b', low):
            return 'progress'
    if task:
        return 'task'
    if when and re.search(r'\b(by|before|due|until|till|deadline|on)\b', low):
        return 'task'
    if find_time(sentence)[0] is not None and re.search(r'\b(at|by|before|until|till)\b', low) \
            and not re.search(r"\b(feel|feeling|felt|was|were|am|i'm|tired|slept|woke)\b", low):
        return 'task'                                               # "Talk at 7:30 pm", "Lunch with Ana at 1"
    if progress:
        return 'progress'
    return 'note'


def task_text(sentence):
    """A tidy to-do line: no 'todo:' label, no 'I need to', first letter capital."""
    text = re.sub(r'^\s*(todo|to-do|to do|task|deadline|reminder)\s*[:\-]\s*', '', sentence, flags=re.I)
    text = re.sub(r"^\s*((i|we)\s+)?(really\s+)?(need|needs|have|has|got)\s+to\s+", '', text, flags=re.I)
    text = re.sub(r"^\s*(i|we)\s+(must|should)\s+", '', text, flags=re.I)
    text = re.sub(r"^\s*(i|we)\s+(have|has|got|'ve got)\s+(a|an)\s+(?=(deadline|meeting|call|appointment|exam|class|presentation|talk|interview)\b)", '', text, flags=re.I)
    text = re.sub(r"^\s*(remember to|don'?t forget to|do not forget to|remind me to|must|should)\s+", '', text, flags=re.I)
    text = text.strip().rstrip('.!')
    return text[:1].upper() + text[1:] if text else sentence.strip()


def strip_label(sentence):
    return re.sub(r'^\s*(idea|ideas|progress|done|note|feeling)\s*[:\-]\s*', '', sentence, flags=re.I).strip()


def sort_update(text, today=None, now=None):
    """Sort a quick update into the journal.

    Returns {'topic': str, 'note': str, 'idea': str, 'progress': str,
             'tasks': [(task text, due date or None)], 'parts': [(kind, text)]}.

    With `today` only, deadlines are whole days; otherwise times count too ("at 12:00 pm")."""
    if today is None:
        now = now or datetime.now().astimezone()
    today = today or now.date()
    text = (text or '').strip()
    result = {'topic': '', 'note': [], 'idea': [], 'progress': [], 'tasks': [], 'parts': []}
    if not text:
        return {**result, 'note': '', 'idea': '', 'progress': ''}
    # "Thesis: finished chapter 2" names the topic first.
    head = re.match(r'^\s*(?:topic\s*[:\-]\s*)?([A-Za-z0-9][\w &/+\-]{1,40}?)\s*:\s+(.+)$', text, flags=re.S)
    if head and head.group(1).lower() not in ('todo', 'to-do', 'to do', 'task', 'deadline', 'reminder', 'idea', 'ideas',
                                               'progress', 'done', 'note', 'feeling') and len(head.group(1).split()) <= 4:
        result['topic'] = head.group(1).strip()
        text = head.group(2)
    for sentence in split_sentences(text):
        kind = classify(sentence)
        if kind == 'task':
            when, _ = find_due(sentence, now) if now else find_date(sentence, today)
            item = task_text(sentence)
            result['tasks'].append((item, when))
            result['parts'].append(('task', item))
        else:
            clean = strip_label(sentence)
            result[kind].append(clean)
            result['parts'].append((kind, clean))
    for key in ('note', 'idea', 'progress'):
        result[key] = ' '.join(result[key])
    return result


def sorted_summary(result, today=None):
    """'Saved: 1 to-do (due Friday), work progress and a note.'"""
    bits = []
    tasks = result['tasks']
    if tasks:
        dues = [describe_due(when, today) for _, when in tasks if when]
        word = f'{len(tasks)} to-do' + ('s' if len(tasks) > 1 else '')
        bits.append(word + (f" (due {', '.join(dues)})" if dues else ''))
    for key, name in (('progress', 'work progress'), ('idea', 'an idea'), ('note', 'a note')):
        if result[key]:
            bits.append(name)
    if result['topic']:
        bits.append(f"topic: {result['topic']}")
    if not bits:
        return ''
    listed = bits[0] if len(bits) == 1 else ', '.join(bits[:-1]) + ' and ' + bits[-1]
    return 'Filed as ' + listed + '.'


# ---- answering questions ----------------------------------------------------------------------
STOP = set('''a about didn doesn don isn wasn haven above after again all am an and any anything are as at be been before being below between both
but by can could did do does doing done for from had has have having he her here hers him his how i if in into is it
its just me mentioned mention my myself no nor not now of off on once only or other our out over said say says
she should so some something such tell telling told than that the their them then there these they this those
through to too under until up very was we were what when where which while who whom why will with would you your
moodi ever already yet anyone something thing things remember remind recall wrote write written note notes
please know let'''.split())


def stem(word):
    word = word.lower()
    for suffix in ('ations', 'ation', 'ings', 'ing', 'ies', 'ied', 'ed', 'es', 's'):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[:-len(suffix)] + ('y' if suffix in ('ies', 'ied') else '')
    return word


def keywords(question):
    words = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9'\-]*", question.lower().replace('\u2019', "'"))
    # "what's", "didn't", "Ana's": drop the short ending so the word itself is matched.
    words = [re.sub(r"'(s|t|re|ve|ll|d|m)?$", '', w).strip("'-") for w in words]
    return [stem(w) for w in words if w not in STOP and len(w) > 1]


def _fmt_day(day, today):
    when = date.fromisoformat(day[:10])
    days = (today - when).days
    if days == 0:
        return 'today'
    if days == 1:
        return 'yesterday'
    if 0 < days < 7:
        return f'on {when.strftime("%A")}'
    return f'on {when.strftime("%a")} {when.day} {when.strftime("%b")}'


def _day_range(question, today):
    low = question.lower()
    if 'yesterday' in low:
        return today - timedelta(days=1), today - timedelta(days=1), 'yesterday'
    if re.search(r'\btoday\b', low):
        return today, today, 'today'
    if 'last week' in low:
        start = today - timedelta(days=today.weekday() + 7)
        return start, start + timedelta(days=6), 'last week'
    if 'this week' in low:
        start = today - timedelta(days=today.weekday())
        return start, today, 'this week'
    m = re.search(r'\b(?:on|last)\s+' + _WEEKDAY + r'\b', low)
    if m:
        word = m.group(1)
        target = WEEKDAY_SHORT.get(word[:4], WEEKDAY_SHORT.get(word[:3]))
        back = (today.weekday() - target) % 7 or 7
        day = today - timedelta(days=back)
        return day, day, f'on {day.strftime("%A")}'
    return None


def _snippet(text, words, limit=150):
    text = ' '.join(text.split())
    if len(text) <= limit:
        return text
    low = text.lower()
    spots = [low.find(w) for w in words if low.find(w) >= 0]
    start = max(0, min(spots) - 40) if spots else 0
    piece = text[start:start + limit]
    return ('…' if start else '') + piece.strip() + ('…' if start + limit < len(text) else '')


def answer(store, question, today=None):
    """Answer a question from the journal and the to-do list.

    Returns {'headline': str, 'lines': [str], 'found': int}."""
    from .core import MOODS, feeling_summary
    today = today or datetime.now().astimezone().date()
    low = question.lower().strip()
    todos = [dict(r) for r in store.db.execute('SELECT * FROM todos ORDER BY id')]
    open_tasks = [t for t in todos if not t['done_at']]

    # Deadlines and the to-do list.
    if re.search(r'\b(deadline|deadlines|due|overdue)\b', low) or re.search(r"what('?s| is| do i have)\b.*\b(this week|today|tomorrow|coming up|next)", low):
        words = [w for w in keywords(low) if w not in ('deadline', 'due', 'overdue', 'week', 'today', 'tomorrow', 'next',
                                                        'coming', 'upcoming', 'thi', 'have', 'got', 'any')]
        dated = sorted((t for t in open_tasks if t.get('due')), key=lambda t: t['due'])
        if words:
            dated = [t for t in dated if any(w in stem_text(t['text']) for w in words)] or \
                    [t for t in open_tasks if any(w in stem_text(t['text']) for w in words)]
        else:
            horizon = 7 if 'week' in low else 1 if 'tomorrow' in low else 0 if re.search(r'\btoday\b', low) else 30
            dated = [t for t in dated if (parse_due(t['due'])[0] - today).days <= horizon]
        if not dated:
            return {'headline': 'Nothing with a deadline' + (' matches that.' if words else ' coming up.'),
                    'lines': ['Write a task with a date, like "Submit the report by Friday", and I will keep track of it.'],
                    'found': 0}
        lines = [f"{t['text']}: due {describe_due(t.get('due'), today)}" if t.get('due') else f"{t['text']}: no date set"
                 for t in dated[:8]]
        return {'headline': f"You have {len(dated)} deadline{'s' if len(dated) > 1 else ''}" +
                            (' coming up.' if not words else ' that match.'), 'lines': lines, 'found': len(dated)}
    if re.search(r"\b(to-?do|todo|tasks?)\b", low) and re.search(r"\b(what|which|list|show|open|left|my)\b", low) \
            and not re.search(r'\b(did i|have i)\s+(finish|complete|do|tick)', low):
        if not open_tasks:
            return {'headline': 'Your to-do list is empty.', 'lines': [], 'found': 0}
        lines = [t['text'] + (f" (due {describe_due(t['due'], today)})" if t.get('due') else '') for t in open_tasks[:10]]
        return {'headline': f"{len(open_tasks)} task{'s' if len(open_tasks) > 1 else ''} on your list.", 'lines': lines,
                'found': len(open_tasks)}

    # What happened on a day or in a week.
    span = _day_range(low, today)
    if span and re.search(r'\b(what did i|what have i|how did i|how was i|how was my|what happened|feel|felt|do|did)\b', low):
        start, end, name = span
        rows = [dict(r) for r in store.db.execute(
            'SELECT * FROM entries WHERE local_day BETWEEN ? AND ? ORDER BY timestamp', (start.isoformat(), end.isoformat()))]
        done = [dict(r) for r in store.db.execute(
            'SELECT * FROM todos WHERE substr(done_at,1,10) BETWEEN ? AND ? ORDER BY done_at', (start.isoformat(), end.isoformat()))]
        if not rows and not done:
            return {'headline': f'I have nothing from {name}.', 'lines': [], 'found': 0}
        lines = []
        if re.search(r'\b(feel|felt|mood|how was i)\b', low) and rows:
            lines.append(feeling_summary(rows))
        lines += [f"Done: {t['text']}" for t in done[:6]]
        lines += [f"Progress: {_snippet(e['progress'], [])}" for e in rows if e['progress']][:4]
        lines += [f"Idea: {_snippet(e['idea'], [])}" for e in rows if e['idea']][:2]
        if not re.search(r'\b(feel|felt|mood)\b', low):
            lines += [f"Note: {_snippet(e['note'], [])}" for e in rows if e['note']][:3]
        return {'headline': f"Here is {name}" + (f": {len(rows)} check-in{'s' if len(rows) != 1 else ''}"
                                                   f"{f' and {len(done)} task(s) done' if done else ''}." if rows or done else '.'),
                'lines': lines or ['Only check-ins without notes.'], 'found': len(rows) + len(done)}

    # "Did I tell you about ...?" and anything else: search everything I was told.
    words = keywords(low)
    if not words:
        return {'headline': 'Tell me what to look for.', 'lines': ['For example: "Did I tell you about the telescope proposal?"'],
                'found': 0}
    hits = []
    for e in store.db.execute('SELECT * FROM entries ORDER BY timestamp DESC'):
        e = dict(e)
        for field, label in (('topic', 'topic'), ('progress', 'progress'), ('idea', 'idea'), ('note', 'note')):
            text = e[field]
            if not text:
                continue
            stems = stem_text(text)
            score = sum(1 for w in words if w in stems)
            if score:
                hits.append((score, e['timestamp'], f"{_fmt_day(e['timestamp'], today).capitalize()} ({label}"
                             f"{', ' + MOODS[e['mood']][0].lower() if label == 'note' else ''}): {_snippet(text, words)}"))
    for t in todos:
        stems = stem_text(t['text'])
        score = sum(1 for w in words if w in stems)
        if score:
            state = (f"done {_fmt_day(t['done_at'], today)}" if t['done_at'] else
                     f"on your to-do list" + (f", due {describe_due(t['due'], today)}" if t.get('due') else ''))
            hits.append((score + .5, t['done_at'] or t['created_at'], f"To-do: {t['text']} ({state})"))
    if not hits:
        return {'headline': 'No, I could not find that.', 'lines': [f"I looked for: {', '.join(words)}. Maybe you used other words?"],
                'found': 0}
    best = max(score for score, _, _ in hits)
    need = max(1, min(len(words), best))
    strong = [h for h in hits if h[0] >= need] or hits
    strong.sort(key=lambda h: (h[0], h[1]), reverse=True)
    yes = 'Yes. ' if re.match(r'(did|have|had) i\b', low) else ''
    headline = f"{yes}I found {len(strong)} place{'s' if len(strong) > 1 else ''} where you mentioned it."
    return {'headline': headline, 'lines': [h[2] for h in strong[:5]], 'found': len(strong)}


def stem_text(text):
    return ' ' + ' '.join(stem(w) for w in re.findall(r"[a-zA-Z0-9][a-zA-Z0-9'\-]*", text.lower())) + ' '


def answer_text(result, limit=None):
    lines = result['lines'] if limit is None else result['lines'][:limit]
    return '\n'.join([result['headline']] + [f'• {line}' for line in lines])


# ---- reminders: "Remind me in 5 minutes and make sure I submitted at the deadline" -----------
REMIND = r"\b(remind|ping|nudge|alert)\s+me\b|\bset\s+(a\s+|an\s+)?(reminder|alarm)\b|\breminder\b"
CHECK = (r"\bmake\s+sure\b|\bcheck\s+(on|with|in\s+with|up\s+on)\s+me\b|\bask\s+me\s+(if|whether)\b|"
         r"\bfollow\s+up\b|\bcheck\s+(if|whether|that)\s+i\b")
_PAST = {'submitted': 'submit', 'submited': 'submit', 'sent': 'send', 'finished': 'finish', 'done': 'do',
         'called': 'call', 'paid': 'pay', 'emailed': 'email', 'uploaded': 'upload', 'completed': 'complete',
         'written': 'write', 'wrote': 'write', 'booked': 'book', 'replied': 'reply', 'handed': 'hand',
         'signed': 'sign', 'printed': 'print', 'prepared': 'prepare', 'registered': 'register', 'applied': 'apply',
         'returned': 'return', 'did': 'do'}


def _imperative(words):
    """'submitted the abstract' -> 'Submit the abstract'."""
    parts = words.split(maxsplit=1)
    if not parts:
        return ''
    text = _PAST.get(parts[0].lower(), parts[0]) + (' ' + parts[1] if len(parts) > 1 else '')
    return text[:1].upper() + text[1:]


def is_reminder_request(text):
    low = (text or '').lower()
    return bool(re.search(REMIND, low) or (re.search(CHECK, low) and
                                            (find_time(low)[0] is not None or find_date(low)[0] is not None)))


def parse_reminder(text, now=None):
    """Read a request like "Hey MOODI, I have a deadline at 10:00 pm. Remind me in 5 minutes
    and make sure that I have submitted at the deadline."

    Returns None when the text asks for no reminder, otherwise a dict:
      task       the to-do to add ("Deadline at 10:00 pm"), or None
      due        its deadline (datetime or date), or None
      remind_at  when to remind (datetime), or None
      check_at   when to ask whether it is done (datetime), or None
      check      True when the user asked MOODI to make sure
      about      what the reminder is about ("Deadline at 10:00 pm", "Drink water")
      problem    a sentence to show when something is missing, or ''
      text       the words as typed"""
    if not is_reminder_request(text):
        return None
    now = (now or datetime.now().astimezone()).replace(tzinfo=None, microsecond=0)
    clean = re.sub(r'^\s*(hey|hi|hello|ok|okay|dear)?\s*,?\s*moodi\s*[,!:.]?\s*', '', text.strip(), flags=re.I)
    clean = re.sub(r'^\s*(hey|hi|hello)\s*[,!]\s*', '', clean, flags=re.I)
    result = {'task': None, 'due': None, 'remind_at': None, 'check_at': None, 'check': False, 'about': '',
              'problem': '', 'text': text}
    reminder_clause, check_about, before = '', '', None
    other = []
    for sentence in split_sentences(clean):
        low = sentence.lower()
        if not re.search(REMIND, low) and not re.search(CHECK, low):
            other.append(sentence)
            continue
        # "Remind me in 5 minutes and make sure that I ..." holds two requests.
        pieces = re.split(r'\s*,?\s*\b(?:and|also|then)\b\s+(?=(?:please\s+)?(?:make\s+sure|check|ask\s+me|follow|remind|ping|nudge|alert))',
                          sentence, flags=re.I)
        for piece in pieces:
            plow = piece.lower()
            if re.search(CHECK, plow):
                result['check'] = True
                what = re.search(r"\b(?:make\s+sure|check)\s+(?:that\s+|if\s+|whether\s+)?(?:i|i'?ve|i\s+have)\s+"
                                 r"(?:have\s+|had\s+)?(.+)$", piece, flags=re.I)
                if what and not check_about:
                    check_about = _imperative(re.sub(r'\s+(by|before|at|until|on)\s+.*$', '', what.group(1)).strip(' .!'))
                if not re.search(r"\b(the\s+)?(deadline|due\s+time|then|it\s+is\s+due|it'?s\s+due)\b", plow):
                    when, _ = find_due(piece, now)            # "make sure I submitted it by 10 pm"
                    if when is not None and result['due'] is None:
                        result['due'] = when
            elif re.search(REMIND, plow):
                start = re.search(REMIND, plow).start()
                head = re.sub(r'[\s,;-]*\b(please|pls|kindly|and|so|also|can you|could you)\s*$', '', piece[:start],
                              flags=re.I).strip(' ,;-')
                if head:
                    other.append(head)                          # "Deadline at 10 am, remind me at 9"
                reminder_clause = piece[start:]
            elif piece.strip():
                other.append(piece)
    # When to remind: "in 5 minutes", "at 9:30 pm", "tomorrow at 8", "30 minutes before".
    if reminder_clause:
        rlow = reminder_clause.lower()
        ahead = re.search(r'\b(\d+|an?|one|two|three|half an?)\s*(hours?|hrs?|minutes?|mins?)\s+(before|earlier|ahead)\b', rlow)
        topic = re.search(r'\b(?:to|about|that|of)\s+(.+)$', reminder_clause, flags=re.I)
        when, _ = find_due(reminder_clause, now)
        if ahead:
            n = ahead.group(1)
            n = 30 if n.startswith('half') else int(n) if n.isdigit() else NUMBER_WORDS.get(n, 1)
            before = timedelta(hours=n) if ahead.group(2).startswith('h') and not n == 30 else timedelta(minutes=n)
        elif isinstance(when, datetime):
            result['remind_at'] = when
        elif isinstance(when, date):
            result['remind_at'] = datetime.combine(when, time(9, 0))
        if topic:
            about = re.sub(r'\b(in\s+(\d+|an?|one|two|three|half an?)\s*(hours?|hrs?|h|minutes?|mins?)|'
                           r'(at|by|around)\s+\d{1,2}([:.]\d{2})?\s*([ap]\.?\s?m\.?)?|today|tonight|tomorrow|'
                           r'(at|by)\s+(noon|midday|midnight))\b', '', topic.group(1), flags=re.I)
            about = re.sub(r'\b(exactly|precisely|sharp|please|pls|again|now|then|on time|okay|ok|right)\b', '', about,
                           flags=re.I)
            about = re.sub(r'\s+', ' ', about).strip(' .,!?')
            if about and not re.match(r'^(it|this|that|the deadline|me|them|everything)$', about, flags=re.I):
                result['about'] = about[:1].upper() + about[1:]
    # The deadline comes from the other sentences ("I have a deadline at 10:00 pm").
    for sentence in other:
        when, words = find_due(sentence, now)
        if when is not None:
            if isinstance(when, datetime) and re.match(r'in\s', words or ''):
                # "a deadline in 10 min" becomes "a deadline at 10:00 pm", which stays true.
                sentence = sentence.replace(words, f'at {fmt_clock(when.time())}' +
                                            ('' if when.date() == now.date() else f' {describe_due(when.date(), now.date())}'))
            result['task'] = task_text(sentence)
            result['due'] = when
            break
    if result['task'] is None and other:
        joined = ' '.join(s.strip() for s in other if s.strip())
        if joined and classify(joined) == 'task':
            result['task'] = task_text(joined)
    if result['task'] is None and result['check'] and check_about and \
            not re.match(r'^(it|this|that|do|do it|finish it|submit it|do that)$', check_about, flags=re.I):
        result['task'] = check_about                            # "make sure I submitted the abstract by 11 pm"
    if result['task'] and not result['about']:
        result['about'] = result['task']
    result['about'] = result['about'] or 'Your reminder'
    due_at = due_datetime(result['due']) if result['due'] is not None else None
    if before and due_at:
        result['remind_at'] = due_at - before
    if result['remind_at'] is None and reminder_clause:
        if isinstance(result['due'], datetime):
            result['remind_at'] = result['due'] - timedelta(hours=1)   # "remind me" with only a deadline
        elif not result['check']:
            result['problem'] = 'When should I remind you? For example "in 10 minutes" or "at 9:30 pm".'
    if result['check']:
        if isinstance(result['due'], datetime):
            result['check_at'] = result['due']
        elif isinstance(result['due'], date):
            result['check_at'] = datetime.combine(result['due'], time(18, 0))   # a whole day: ask at 6 pm
        elif not result['problem']:
            result['problem'] = 'When is it due? For example "at 10 pm" or "tomorrow at 9".'
    for key in ('remind_at', 'check_at'):
        if result[key] and result[key] < now - timedelta(minutes=1) and not result['problem']:
            result['problem'] = f"That time has already passed ({fmt_clock(result[key].time())})."
    return result


def reminder_summary(plan, now=None):
    """What MOODI says back: 'Okay! I'll remind you at 5:05 pm, and at 10:00 pm I'll check that you submitted it.'"""
    now = (now or datetime.now().astimezone()).replace(tzinfo=None)
    today = now.date()
    bits = []
    if plan.get('added'):
        bits.append(f"I put \"{plan['task']}\" on your list" +
                    (f", due {describe_due(plan['due'], today, now)}" if plan['due'] else '') + '.')
    when = []
    if plan['remind_at']:
        about = '' if plan.get('added') or plan['about'] == 'Your reminder' else \
            f" to {plan['about'][:1].lower() + plan['about'][1:]}"
        day = '' if plan['remind_at'].date() == today else f" {describe_due(plan['remind_at'].date(), today)}"
        when.append(f"I'll remind you{about} at {fmt_clock(plan['remind_at'].time())}{day}")
    if plan.get('check_at'):
        done = 'you submitted it' if re.search(r'submit', plan.get('text', ''), flags=re.I) else 'it is done'
        day = '' if plan['check_at'].date() == today else f" {describe_due(plan['check_at'].date(), today)}"
        when.append(f"at {fmt_clock(plan['check_at'].time())}{day} I'll check that {done}")
    if when:
        sentence = ', and '.join(when) + '.'
        bits.append(('Okay! ' if not bits else '') + sentence[:1].upper() + sentence[1:])
    return ' '.join(bits)
