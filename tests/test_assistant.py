"""MOODI as a personal assistant: deadlines from plain words, sorting a quick update,
editing tasks, and answering "Did I tell you...?" from the journal."""
from datetime import date, datetime, timedelta
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi.core import Store
from moodi import assistant as a

FRIDAY=date(2026,12,11)


class DateTests(unittest.TestCase):
    def check(self,text,expected):
        self.assertEqual(a.find_date(text,FRIDAY)[0],expected,text)

    def test_words_and_numbers(self):
        self.check('Submit the report by Friday',FRIDAY)
        self.check('send the slides tomorrow',date(2026,12,12))
        self.check('meeting on Monday',date(2026,12,14))
        self.check('next Friday',date(2026,12,18))
        self.check('Friday next week',date(2026,12,18))
        self.check('next Wednesday',date(2026,12,16))
        self.check('due 15 Dec',date(2026,12,15))
        self.check('December 20th',date(2026,12,20))
        self.check('the 3rd of January',date(2027,1,3))
        self.check('15/12',date(2026,12,15))
        self.check('5/1/2027',date(2027,1,5))
        self.check('2027-01-05',date(2027,1,5))
        self.check('in 3 days',date(2026,12,14))
        self.check('in two weeks',date(2026,12,25))
        self.check('by the end of the month',date(2026,12,31))
        self.check('this weekend',date(2026,12,12))
        self.check('the day after tomorrow',date(2026,12,13))
        self.check('call mum tonight',FRIDAY)
        self.check('Jan 3',date(2027,1,3))
        self.check('I slept 3.5 hours',None)
        self.check('chapter 2 is hard',None)
        self.check('nothing to see here',None)

    def test_describe(self):
        self.assertEqual(a.describe_due(FRIDAY,FRIDAY),'today')
        self.assertEqual(a.describe_due('2026-12-12',FRIDAY),'tomorrow')
        self.assertEqual(a.describe_due(date(2026,12,15),FRIDAY),'Tuesday')
        self.assertEqual(a.describe_due(date(2026,12,30),FRIDAY),'30 Dec')
        self.assertEqual(a.describe_due(date(2027,2,1),FRIDAY),'1 Feb 2027')
        self.assertEqual(a.describe_due(date(2026,12,9),FRIDAY),'overdue since 9 Dec')


class SortTests(unittest.TestCase):
    def test_sentences_go_where_they_belong(self):
        r=a.sort_update('Thesis: finished chapter 2. Need to send it to Ana by Monday. Feeling tired but ok.',FRIDAY)
        self.assertEqual(r['topic'],'Thesis')
        self.assertEqual(r['progress'],'finished chapter 2.')
        self.assertEqual(r['tasks'],[('Send it to Ana by Monday',date(2026,12,14))])
        self.assertEqual(r['note'],'Feeling tired but ok.')
        self.assertEqual(a.sorted_summary(r,FRIDAY),'Filed as 1 to-do (due Monday), work progress, a note and topic: Thesis.')

    def test_kinds(self):
        for text,kind in [('Email the supervisor about funding','task'),('remember to pay rent on 15 Dec','task'),
                          ("Don't forget the dentist on Tuesday",'task'),('todo: book flights','task'),
                          ('Submitted the proposal!','progress'),('I wrote the introduction','progress'),
                          ('progress: ran the retrieval code','progress'),('What if we measured it twice','idea'),
                          ('idea: a demo with real spectra','idea'),('Maybe we could split the class in two','idea'),
                          ('feeling a bit lost today','note'),('The referee report was harsh','note')]:
            self.assertEqual(a.classify(text),kind,text)

    def test_labels_and_lists(self):
        r=a.sort_update('todo: book flights; progress: ran the retrieval code\nidea: try a new filter',FRIDAY)
        self.assertEqual(r['tasks'],[('Book flights',None)])
        self.assertEqual((r['progress'],r['idea'],r['note']),('ran the retrieval code','try a new filter',''))
        self.assertEqual(a.sort_update('',FRIDAY)['tasks'],[])
        self.assertEqual(a.sorted_summary(a.sort_update('just tired',FRIDAY)),'Filed as a note.')

    def test_questions(self):
        for text in ('Did I tell you about the telescope proposal?','what is due this week','When is the report due',
                     'Any deadlines tomorrow','what did I do yesterday'):
            self.assertTrue(a.is_question(text),text)
        for text in ('Finished the draft.','Need to call Ana','','How I feel is fine.'):
            self.assertFalse(a.is_question(text),text)


class StoreAndAnswerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name))
        self.today=datetime.now().astimezone().date()
    def tearDown(self):
        self.store.close();self.tmp.cleanup()

    def test_edit_and_deadlines(self):
        first=self.store.add_todo('Submit report',due=self.today+timedelta(days=2))
        late=self.store.add_todo('Pay rent',due=self.today-timedelta(days=1))
        far=self.store.add_todo('Plan the trip',due=self.today+timedelta(days=20))
        undated=self.store.add_todo('Read paper')
        self.assertEqual([t['id'] for t in self.store.deadlines(self.today,3)],[late,first])
        self.store.update_todo(first,'  Submit the   final report ',self.today)
        task=[t for t in self.store.todos() if t['id']==first][0]
        self.assertEqual((task['text'],task['due']),('Submit the final report',self.today.isoformat()))
        self.store.update_todo(far,'Plan the trip',None)
        self.assertIsNone([t for t in self.store.todos() if t['id']==far][0]['due'])
        with self.assertRaises(ValueError):self.store.update_todo(undated,'   ')
        with self.assertRaises(ValueError):self.store.update_todo(9999,'Ghost')
        self.store.set_todo_done(late)
        self.assertEqual([t['id'] for t in self.store.deadlines(self.today,3)],[first])

    def test_old_journal_gets_the_deadline_column(self):
        path=Path(self.tmp.name)/'old';path.mkdir()
        db=sqlite3.connect(path/'journal.sqlite3')
        db.executescript('CREATE TABLE todos (id INTEGER PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL, done_at TEXT);'
                         "INSERT INTO todos(text,created_at) VALUES ('Old task','2026-11-01T09:00:00+00:00');")
        db.commit();db.close()
        old=Store(path)
        self.assertEqual([(t['text'],t['due']) for t in old.todos()],[('Old task',None)])
        old.close()

    def test_answers(self):
        y=datetime.now().astimezone()-timedelta(days=1)
        self.store.add(mood='joy',intensity=3,pressure=1,topic='Telescope',progress='Sent the telescope proposal to Ana',when=y)
        self.store.add(mood='anxiety',intensity=4,pressure=4,note='Worried about the funding meeting',when=y)
        self.store.add_todo('Submit the report',due=self.today+timedelta(days=1))
        done=self.store.add_todo('Book flights');self.store.set_todo_done(done)
        r=a.answer(self.store,'Did I tell you about the telescope proposal?')
        self.assertTrue(r['headline'].startswith('Yes.') and r['found']>=1)
        self.assertIn('Sent the telescope proposal to Ana',r['lines'][0])
        self.assertIn('Yesterday',r['lines'][0])
        r=a.answer(self.store,'Did I mention the dentist?')
        self.assertEqual(r['found'],0);self.assertIn('could not find',r['headline'])
        r=a.answer(self.store,'What is due this week?')
        self.assertEqual(r['found'],1);self.assertIn('Submit the report: due tomorrow',r['lines'])
        r=a.answer(self.store,'When is the report due?')
        self.assertIn('tomorrow',r['lines'][0])
        r=a.answer(self.store,'What did I do yesterday?')
        self.assertTrue(any('Sent the telescope proposal' in line for line in r['lines']),r)
        r=a.answer(self.store,'How did I feel yesterday?')
        self.assertIn('A mixed day',' '.join(r['lines']))
        r=a.answer(self.store,"What's on my to-do list?")
        self.assertEqual(r['lines'],['Submit the report (due tomorrow)'])
        r=a.answer(self.store,'Did I book the flights?')
        self.assertTrue(any('Book flights' in line and 'done' in line for line in r['lines']),r)
        self.assertIn('Yes.',a.answer_text(a.answer(self.store,'did I tell you about funding?')))


if __name__=='__main__':
    unittest.main()
