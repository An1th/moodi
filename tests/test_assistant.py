"""MOODI as a personal assistant: deadlines from plain words, sorting a quick update,
editing tasks, and answering "Did I tell you...?" from the journal."""
from datetime import date, datetime, time, timedelta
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
                          ('feeling a bit lost today','note'),("I shouldn't have a distraction",'note'),("We mustn't panic",'note'),('The referee report was harsh','note')]:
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


class TimeTests(unittest.TestCase):
    """Deadlines with a time (0.26): "today at 12:00 pm", "by 5pm", "in 2 hours"."""
    NOW=datetime(2026,12,12,9,40)

    def due(self,text):
        return a.find_due(text,self.NOW)[0]

    def test_times(self):
        D=lambda h,m=0,day=12:datetime(2026,12,day,h,m)
        self.assertEqual(self.due('I have a deadline today at 12:00 pm'),D(12))
        self.assertEqual(self.due('Submit the poster by 5pm'),D(17))
        self.assertEqual(self.due('Report due at 12.30 tomorrow'),D(12,30,13))
        self.assertEqual(self.due('Call Ana at 4'),D(16))
        self.assertEqual(self.due('Meeting at 10 tomorrow'),D(10,0,13))
        self.assertEqual(self.due('Send the slides in 2 hours'),D(11,40))
        self.assertEqual(self.due('in half an hour'),D(10,10))
        self.assertEqual(self.due('Hand in the form by noon'),D(12))
        self.assertEqual(self.due('Deadline at 8:15 am'),D(8,15,13),'a time already past today means tomorrow')
        self.assertEqual(self.due('Talk at 7:30 in the evening'),D(19,30))
        self.assertEqual(self.due('Abstract by 23:59 on Monday'),D(23,59,14))
        self.assertEqual(self.due('By 9 Friday'),D(9,0,18))
        self.assertEqual(self.due('12 am tomorrow'),D(0,0,13))
        self.assertEqual(self.due('Pay rent by 15 Dec'),date(2026,12,15),'no time: the whole day')
        self.assertEqual(self.due('Submit by 12.10.2026'),date(2026,10,12),'a date with dots is not 12 o\'clock')
        self.assertEqual(self.due('Read 12 pages by Monday'),date(2026,12,14))
        self.assertIsNone(self.due('Finished 3.5 pages'))

    def test_sorting_keeps_the_time(self):
        r=a.sort_update('I have a deadline today at 12:00 pm. Lunch with Ana at 1. Feeling tired at 4.',now=self.NOW)
        self.assertEqual(r['tasks'],[('Deadline today at 12:00 pm',datetime(2026,12,12,12)),
                                     ('Lunch with Ana at 1',datetime(2026,12,12,13))])
        self.assertEqual(r['note'],'Feeling tired at 4.')
        self.assertIn('due today at 12:00 pm',a.sorted_summary(r,date(2026,12,12)))

    def test_describe_and_overdue(self):
        now=self.NOW
        self.assertEqual(a.describe_due('2026-12-12T12:00',now=now),'today at 12:00 pm')
        self.assertEqual(a.describe_due('2026-12-12T09:00',now=now),'overdue since 9:00 am')
        self.assertEqual(a.describe_due('2026-12-13T17:30',now=now),'tomorrow at 5:30 pm')
        self.assertEqual(a.describe_due('2026-12-15T00:05',now=now),'Tuesday at 12:05 am')
        self.assertTrue(a.is_overdue('2026-12-12T09:00',now) and not a.is_overdue('2026-12-12',now))
        self.assertEqual(a.parse_due('2026-12-12T12:00'),(date(2026,12,12),time(12,0)))
        self.assertEqual(a.due_datetime('2026-12-12'),datetime(2026,12,12,23,59))


class HourReminderStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name))
    def tearDown(self):
        self.store.close();self.tmp.cleanup()

    def at(self,h,m=0):
        return datetime(2026,12,12,h,m)

    def soon(self,h,m=0):
        return [t['text'] for t in self.store.due_soon(self.at(h,m))]

    def test_an_hour_before(self):
        nine=self.at(9).astimezone()
        self.store.add_todo('Deadline',when=nine,due=self.at(12))
        self.store.add_todo('Whole day',when=nine,due=date(2026,12,12))
        self.assertEqual(self.store.todos()[0]['due'],'2026-12-12T12:00')
        self.assertEqual(self.soon(10,59),[])
        self.assertEqual(self.soon(11),['Deadline'])
        self.assertEqual(self.soon(11,45),['Deadline'],'still due while not yet reminded (MOODI was closed)')
        self.assertEqual(self.soon(12,1),[],'no reminder once the deadline has passed')
        self.store.mark_reminded(self.store.todos()[0]['id'],self.at(11).astimezone())
        self.assertEqual(self.soon(11,5),[],'only once')

    def test_written_late_and_moved(self):
        late=self.store.add_todo('Quick one',when=self.at(10,40).astimezone(),due='2026-12-12T11:20')
        rush=self.store.add_todo('Too close',when=self.at(11,15).astimezone(),due='2026-12-12T11:20')
        self.assertEqual(self.soon(10,59),[]);self.assertEqual(self.soon(11),['Quick one'],'halfway when less than an hour')
        self.assertEqual(self.soon(11,16),['Quick one'],'no reminder with under ten minutes to go')
        self.store.mark_reminded(late);self.store.set_todo_status(late,'on track')
        self.store.update_todo(late,'Quick one','2026-12-12T15:00')
        task=[t for t in self.store.todos() if t['id']==late][0]
        self.assertEqual((task['reminded_at'],task['status']),(None,None),'a new deadline gets a new reminder')
        self.assertEqual(self.soon(14),['Quick one'])
        self.store.update_todo(late,'Quick one again','2026-12-12T15:00')
        self.store.mark_reminded(late)
        self.store.update_todo(late,'Same deadline, new words','2026-12-12T15:00')
        self.assertEqual(self.soon(14,30),[],'changing only the words keeps the reminder done')
        self.assertEqual([t['due'] for t in self.store.deadlines(date(2026,12,12),0)],['2026-12-12T11:20','2026-12-12T15:00'])
        with self.assertRaises(ValueError):self.store.set_todo_status(rush,'x'*50)

    def test_old_journal_gets_the_new_columns(self):
        path=Path(self.tmp.name)/'old';path.mkdir()
        db=sqlite3.connect(path/'journal.sqlite3')
        db.executescript('CREATE TABLE todos (id INTEGER PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL, done_at TEXT, due TEXT);'
                         "INSERT INTO todos(text,created_at,due) VALUES ('Old task','2026-11-01T09:00:00+00:00','2026-12-20');")
        db.commit();db.close()
        old=Store(path)
        task=old.todos()[0]
        self.assertEqual((task['text'],task['due'],task['reminded_at'],task['status']),('Old task','2026-12-20',None,None))
        old.close()


class ReminderRequestTests(unittest.TestCase):
    """Reminders the user asks for (0.27): "Remind me in 5 minutes and make sure I submitted at the deadline"."""
    NOW=datetime(2026,12,12,17,0)

    def plan(self,text):
        return a.parse_reminder(text,self.NOW)

    def test_the_example(self):
        p=self.plan('hey MOODI, I have a deadline at 10:00 pm. Remind me in 5 minutes and make sure that I have submited at the deadline.')
        self.assertEqual((p['task'],p['due'],p['remind_at'],p['check_at'],p['problem']),
                         ('Deadline at 10:00 pm',datetime(2026,12,12,22),datetime(2026,12,12,17,5),datetime(2026,12,12,22),''))
        self.assertEqual(a.reminder_summary(dict(p,added=True),self.NOW),
                         'I put "Deadline at 10:00 pm" on your list, due today at 10:00 pm. '
                         "I'll remind you at 5:05 pm, and at 10:00 pm I'll check that you submitted it.")

    def test_other_ways_to_ask(self):
        D=lambda h,m=0,day=12:datetime(2026,12,day,h,m)
        cases={'Remind me in 10 minutes to drink water':(None,None,D(17,10),None,'Drink water'),
               'remind me tomorrow at 8 to pay the rent':(None,None,D(8,0,13),None,'Pay the rent'),
               'Remind me to call Ana at 6':(None,None,D(18),None,'Call Ana'),
               'Submit the report at 9 pm. Remind me 30 minutes before.':('Submit the report at 9 pm',D(21),D(20,30),None,None),
               'Make sure I submitted the abstract by 11 pm':('Submit the abstract',D(23),None,D(23),None),
               'Hey MOODI! The poster is due at 6 pm, please remind me in 30 min':('The poster is due at 6 pm',D(18),D(17,30),None,None),
               'Deadline tomorrow at 10 am, remind me at 9 am and check with me at the deadline':
                   ('Deadline tomorrow at 10 am',D(10,0,13),D(9,0,13),D(10,0,13),None),
               'Can you remind me in 2 hours?':(None,None,D(19),None,'Your reminder'),
               'remind me in half an hour to call mum':(None,None,D(17,30),None,'Call mum'),
               'The talk is at 8 pm. Remind me.':('The talk is at 8 pm',D(20),D(19),None,None)}
        for text,(task,due,remind,check,about) in cases.items():
            p=self.plan(text)
            self.assertEqual((p['task'],p['due'],p['remind_at'],p['check_at']),(task,due,remind,check),text)
            if about:self.assertEqual(p['about'],about,text)
            self.assertEqual(p['problem'],'',text)

    def test_a_deadline_in_minutes(self):
        p=a.parse_reminder('I have a deadline in 10 min..remind me in 5 min',datetime(2026,12,11,21,50))
        self.assertEqual((p['task'],p['due'],p['remind_at']),('Deadline at 10:00 pm',datetime(2026,12,11,22),datetime(2026,12,11,21,55)))
        self.assertEqual(a.reminder_summary(dict(p,added=True),datetime(2026,12,11,21,50)),
                         'I put "Deadline at 10:00 pm" on your list, due today at 10:00 pm. I\'ll remind you at 9:55 pm.')

    def test_filler_words_are_not_the_topic(self):
        p=a.parse_reminder('I have a deadline in 10 min, remind me about it exactly in 5 min',datetime(2026,12,11,22,37))
        self.assertEqual((p['task'],p['about'],p['remind_at']),('Deadline at 10:47 pm','Deadline at 10:47 pm',datetime(2026,12,11,22,42)))
        self.assertEqual(self.plan('Remind me in 10 minutes to stretch, please')['about'],'Stretch')

    def test_whole_day_deadline_is_checked_at_six(self):
        p=self.plan('I need to send the slides by Friday. Make sure I did it.')
        self.assertEqual((p['task'],p['due'],p['check_at']),('Send the slides by Friday',date(2026,12,18),datetime(2026,12,18,18)))

    def test_problems_and_not_reminders(self):
        self.assertIn('When should I remind you',self.plan('Remind me')['problem'])
        self.assertIn('When is it due',self.plan('Remind me to check, and make sure I finished it')['problem'])
        for text in ('Finished the draft.','Did I mention the dentist?','Feeling tired at 4','Make sure to rest'):
            self.assertIsNone(self.plan(text),text)
        self.assertFalse(a.is_reminder_request("I shouldn't have a distraction"))


class ReminderStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name))
    def tearDown(self):
        self.store.close();self.tmp.cleanup()

    def test_reminders(self):
        s=self.store
        t=s.add_todo('Deadline',due='2026-12-12T22:00')
        first=s.add_reminder('Deadline',datetime(2026,12,12,17,5),'remind',t)
        s.add_reminder('Deadline',datetime(2026,12,12,22),'check',t)
        s.add_reminder('Drink water',datetime(2026,12,12,17,10).astimezone())
        self.assertEqual(s.due_reminders(datetime(2026,12,12,17,4)),[])
        self.assertEqual([r['id'] for r in s.due_reminders(datetime(2026,12,12,17,5))],[first])
        s.finish_reminder(first)
        self.assertEqual([r['text'] for r in s.due_reminders(datetime(2026,12,12,17,30))],['Drink water'])
        s.update_todo(t,'Deadline','2026-12-13T09:00')
        self.assertEqual([r['at'] for r in s.pending_reminders() if r['kind']=='check'],['2026-12-13T09:00:00'],
                         'the check follows a moved deadline')
        s.update_todo(t,'Deadline','2026-12-14')
        self.assertEqual([r['at'] for r in s.pending_reminders() if r['kind']=='check'],['2026-12-14T18:00:00'])
        self.assertEqual(s.todo(t)['text'],'Deadline');self.assertIsNone(s.todo(999))
        s.delete_todo(t)
        self.assertEqual([r['text'] for r in s.pending_reminders()],['Drink water'],'a removed task takes its reminders along')
        with self.assertRaises(ValueError):s.add_reminder('x',datetime(2026,12,12),'alarm')

    def test_old_journal_gets_the_table(self):
        path=Path(self.tmp.name)/'old';path.mkdir()
        db=sqlite3.connect(path/'journal.sqlite3')
        db.executescript('CREATE TABLE todos (id INTEGER PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL, done_at TEXT);')
        db.commit();db.close()
        old=Store(path)
        self.assertEqual(old.pending_reminders(),[])
        old.close()
