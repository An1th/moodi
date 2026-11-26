"""Kind words MOODI says when it drops by between check-ins.

Edit the lines here to change what MOODI says. Each feeling has a few lines;
MOODI picks a different one from the last time. The lines for a feeling are
used for one hour after you record it.
"""
from datetime import datetime, timedelta
import random

VISIT_MINUTES = 20          # MOODI drops by this often
FEELING_LASTS_MINUTES = 60  # how long a recorded feeling shapes what MOODI says

HYDRATE = 'Stay hydrated. Please take a break and drink something. I care about you.'

WORDS = {
    'joy': ['Keep smiling, you look beautiful.',
            'Your happiness suits you. Enjoy this moment.',
            'I love seeing you like this.'],
    'sadness': ["Are you still sad? Don't worry, it's just a matter of time.",
                'Can you smile a bit for me, please?',
                'I am right here with you. This feeling will pass.'],
    'anxiety': ['Take a deep breath.',
                "Calm down, it's gonna be alright.",
                'One thing at a time. You do not have to do it all at once.'],
    'anger': ['Relax.',
              'Breathe out slowly. It is okay to step away for a minute.',
              'Let your shoulders drop. You are bigger than this moment.'],
    'motivated': ['You are doing a great job.',
                  'Keep working on it.',
                  'Look at you go. I am proud of you.'],
    'demotivated': ['You can still do it.',
                    'Start with one small step. That is enough for now.',
                    'A slow day still counts. I believe in you.'],
    'fear': ['Whatever happens, you can handle it.',
             'Let us take it one step at a time.',
             'You are doing better than your worries say.'],
    'disgust': ['You have put up with a lot today. Be kind to yourself.',
                'It is okay to take a break from it.',
                'This will not last all day.'],
    'calm': ['It is good to see you calm. Enjoy it.',
             'Nice and steady. You are doing well.'],
    'sleepy': ['You look tired. A short rest will help.',
               'Stretch a little and rest your eyes for a minute.'],
    'productive': ['You are getting so much done. Well done.',
                   'Great progress. Remember to rest too.'],
    'unproductive': ['Slow days happen to everyone. Be gentle with yourself.',
                     'Pick one small task and start there.',
                     'You are more than what you get done today.'],
}

# A small gesture to go with the words: comfort gets hearts, good news gets a jump.
COMFORT = ('sadness', 'anxiety', 'fear', 'demotivated', 'disgust', 'unproductive')
CELEBRATE = ('joy', 'motivated', 'productive')


def recent_feeling(entry, now=None):
    """The feeling of the latest check-in, if it was recorded within the last hour."""
    if not entry:
        return None
    now = now or datetime.now().astimezone()
    try:
        age = now - datetime.fromisoformat(entry['timestamp'])
    except (ValueError, TypeError, KeyError):
        return None
    if timedelta(0) <= age <= timedelta(minutes=FEELING_LASTS_MINUTES, seconds=90) and entry.get('mood') in WORDS:
        return entry['mood']
    return None


def pick(mood, previous=None, chooser=random.choice):
    """A line for this feeling, different from the one said last time when there is a choice."""
    lines = [line for line in WORDS[mood] if line != previous] or WORDS[mood]
    return chooser(lines)


def gesture_for(mood):
    return 'love' if mood in COMFORT else 'jump' if mood in CELEBRATE else 'wave'
