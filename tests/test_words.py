"""What MOODI says when it drops by."""
from datetime import datetime, timedelta
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi.core import MOODS
from moodi import words


class WordsTests(unittest.TestCase):
    NOW=datetime.fromisoformat('2026-11-11T12:00:00+05:30')
    def entry(self,mood,minutes_ago):
        return {'mood':mood,'timestamp':(self.NOW-timedelta(minutes=minutes_ago)).isoformat()}

    def test_the_lines_the_user_asked_for_are_there(self):
        asked={'motivated':['You are doing a great job.','Keep working on it.'],
               'sadness':["Are you still sad? Don't worry, it's just a matter of time.",'Can you smile a bit for me, please?'],
               'joy':['Keep smiling, you look beautiful.'],
               'anxiety':['Take a deep breath.',"Calm down, it's gonna be alright."],
               'demotivated':['You can still do it.'],'anger':['Relax.']}
        for mood,lines in asked.items():
            for line in lines:self.assertIn(line,words.WORDS[mood])
        self.assertEqual(words.HYDRATE,'Stay hydrated. Please take a break and drink something. I care about you.')
        self.assertEqual(words.VISIT_MINUTES,20)

    def test_every_feeling_has_at_least_two_lines(self):
        self.assertEqual(set(words.WORDS),set(MOODS))
        for mood,lines in words.WORDS.items():
            self.assertGreaterEqual(len(set(lines)),2,mood)
            self.assertTrue(all('—' not in line for line in lines))

    def test_a_feeling_counts_for_one_hour(self):
        for minutes in (0,20,40,60):
            self.assertEqual(words.recent_feeling(self.entry('sadness',minutes),self.NOW),'sadness')
        self.assertIsNone(words.recent_feeling(self.entry('sadness',62),self.NOW))
        self.assertIsNone(words.recent_feeling(self.entry('sadness',-5),self.NOW))
        self.assertIsNone(words.recent_feeling(None,self.NOW))
        self.assertIsNone(words.recent_feeling({'mood':'joy','timestamp':'nonsense'},self.NOW))

    def test_never_the_same_line_twice_in_a_row(self):
        for mood in MOODS:
            last=None
            for _ in range(30):
                line=words.pick(mood,last)
                self.assertIn(line,words.WORDS[mood]);self.assertNotEqual(line,last)
                last=line
        first=lambda lines:lines[0]
        self.assertEqual(words.pick('sadness',None,first),words.WORDS['sadness'][0])
        self.assertEqual(words.pick('sadness',words.WORDS['sadness'][0],first),words.WORDS['sadness'][1])

    def test_gesture_fits_the_feeling(self):
        self.assertEqual(words.gesture_for('sadness'),'love')
        self.assertEqual(words.gesture_for('joy'),'jump')
        self.assertEqual(words.gesture_for('anger'),'wave')
        self.assertEqual(words.gesture_for(None),'wave')


if __name__=='__main__':unittest.main()
