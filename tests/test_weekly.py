"""The weekly report: tasks finished on each day, Monday to Sunday."""
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi.core import Store, week_title, weekly_markdown


class WeeklyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name))
    def tearDown(self):
        self.store.close();self.tmp.cleanup()
    def done(self,text,stamp):
        todo=self.store.add_todo(text,when=datetime.fromisoformat('2026-11-01T08:00:00+05:30'))
        self.store.set_todo_done(todo,True,when=datetime.fromisoformat(stamp))
        return todo

    def test_week_runs_monday_to_sunday_and_each_task_sits_in_its_day(self):
        self.done('Read the manuscript','2026-11-09T10:00:00+05:30')        # Monday
        self.done('Email Carlos','2026-11-11T09:00:00+05:30')               # Wednesday
        self.done('Prepare the proposal','2026-11-11T17:30:00+05:30')
        self.done('Yoga','2026-11-15T23:50:00+05:30')                       # Sunday, late
        self.done('Last week','2026-11-08T12:00:00+05:30')                  # the Sunday before
        self.done('Next week','2026-11-16T00:10:00+05:30')                  # the Monday after
        self.store.add_todo('Still to do')
        for any_day in ('2026-11-09','2026-11-12','2026-11-15'):
            report=self.store.week_report(any_day)
            self.assertEqual((report['start'],report['end']),('2026-11-09','2026-11-15'))
            self.assertEqual([d['day'] for d in report['days']],[f'2026-11-{n:02}' for n in range(9,16)])
            self.assertEqual([d['tasks'] for d in report['days']],
                             [['Read the manuscript'],[],['Email Carlos','Prepare the proposal'],[],[],[],['Yoga']])
            self.assertEqual(report['total'],4);self.assertEqual(report['open'],['Still to do'])
        self.assertEqual(self.store.week_report('2026-11-08')['days'][6]['tasks'],['Last week'])
        self.assertEqual(self.store.week_report('2026-11-16')['days'][0]['tasks'],['Next week'])

    def test_cleared_tasks_leave_the_list_but_stay_in_the_report(self):
        self.done('Finished and cleared','2026-11-10T10:00:00+05:30')
        self.assertEqual(self.store.clear_done_todos(),1)
        self.assertEqual(self.store.clear_done_todos(),0)
        self.assertEqual(self.store.todos('2026-11-10'),[])
        self.assertEqual(self.store.week_report('2026-11-10')['days'][1]['tasks'],['Finished and cleared'])
        self.assertEqual(len(self.store.backup()['todos']),1)

    def test_removed_and_unticked_tasks_are_not_reported(self):
        gone=self.done('Removed','2026-11-10T10:00:00+05:30');back=self.done('Unticked','2026-11-10T11:00:00+05:30')
        self.store.delete_todo(gone);self.store.set_todo_done(back,False)
        report=self.store.week_report('2026-11-10')
        self.assertEqual(report['total'],0);self.assertEqual(report['open'],['Unticked'])

    def test_a_journal_from_before_this_version_is_upgraded(self):
        self.store.db.execute('DROP TABLE todos')
        self.store.db.execute('CREATE TABLE todos (id INTEGER PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL, done_at TEXT)')
        self.store.db.execute("INSERT INTO todos(text,created_at,done_at) VALUES ('Old task','2026-11-09T08:00:00+05:30','2026-11-09T09:00:00+05:30')")
        self.store.db.commit();self.store.close()
        self.store=Store(Path(self.tmp.name))
        self.assertEqual(self.store.week_report('2026-11-09')['days'][0]['tasks'],['Old task'])
        self.assertEqual(self.store.clear_done_todos(),1)
        self.store.close();self.store=Store(Path(self.tmp.name))            # opening twice must be harmless
        self.assertEqual(self.store.week_report('2026-11-09')['total'],1)

    def test_progress_ideas_and_the_day_summary_sit_in_their_day(self):
        at=lambda stamp:datetime.fromisoformat(stamp)
        self.store.add(mood='sadness',intensity=4,pressure=3,topic='Paper',note='The referee report was harsh.',when=at('2026-11-09T10:15:00+05:30'))
        self.store.add(mood='motivated',intensity=3,pressure=2,idea='Try the method on real light curves.',progress='Met Carlos.',when=at('2026-11-09T15:00:00+05:30'))
        self.store.add(mood='motivated',intensity=3,pressure=5,topic='Talk',progress='Slides half done.',when=at('2026-11-09T18:00:00+05:30'))
        self.store.add(mood='joy',intensity=3,pressure=1,note='Finished the draft of chapter 2.',quick=True,when=at('2026-11-11T11:30:00+05:30'))
        self.store.add(mood='anger',intensity=3,pressure=4,note='Other week.',when=at('2026-11-16T09:00:00+05:30'))
        days=self.store.week_report('2026-11-12')['days']
        self.assertEqual(set(days[0]),{'day','tasks','progress','ideas','overall'})
        self.assertEqual(days[0]['progress'],[{'head':'15:00','text':'Met Carlos.'},{'head':'18:00 · Talk','text':'Slides half done.'}])
        self.assertEqual(days[0]['ideas'],[{'head':'15:00','text':'Try the method on real light curves.'}])
        # The summary comes first; what was written about the feelings follows it.
        summary=days[0]['overall'][0]
        self.assertEqual(summary['head'],'')
        self.assertEqual(summary['text'],'Mostly motivated (2 of 3 check-ins), and also sad. It began sad and ended motivated. '
                                         'Pressure was high (average 3.3 out of 5, highest 5 at 18:00). The strongest feeling was sad at 10:15.')
        self.assertEqual(days[0]['overall'][1:],[{'head':'10:15','text':'The referee report was harsh.'}])
        # A quick update typed in the bubble is kept with the day's feelings.
        self.assertEqual(days[2]['overall'],[{'head':'','text':'Felt happy at the one check-in. Pressure was 1 out of 5.'},
                                             {'head':'11:30','text':'Finished the draft of chapter 2.'}])
        self.assertEqual([len(d['overall']) for d in days],[2,0,2,0,0,0,0],'A day without check-ins has no summary')
        text=weekly_markdown(self.store.week_report('2026-11-12'))
        headings=[line for line in text.splitlines() if line.startswith('## ')]
        self.assertEqual(headings,['## Work progress','## Brainstorming ideas','## How did I feel overall that day','## Still open for next week'])
        self.assertIn('| **15:00** Met Carlos.<br>**18:00 · Talk** Slides half done. |',text)
        self.assertIn('Felt happy at the one check-in. Pressure was 1 out of 5.<br>**11:30** Finished the draft of chapter 2.',text)
        self.assertNotIn('****',text)
        self.assertTrue(all(line.count('|')==8 for line in text.splitlines() if line.startswith('|')))

    def test_day_summaries_read_naturally(self):
        from moodi.core import feeling_summary
        row=lambda mood,pressure,clock,intensity=3:{'mood':mood,'pressure':pressure,'intensity':intensity,'topic':'','timestamp':f'2026-11-10T{clock}:00+05:30'}
        self.assertEqual(feeling_summary([]),'')
        self.assertEqual(feeling_summary([row('calm',2,'09:00'),row('calm',2,'14:00')]),
                         'Felt calm all day (2 check-ins). Pressure was moderate (average 2.0 out of 5).')
        self.assertEqual(feeling_summary([row('joy',1,'09:00'),row('anxiety',4,'14:00',5)]),
                         'A mixed day: happy and overwhelmed. It began happy and ended overwhelmed. '
                         'Pressure was moderate (average 2.5 out of 5, highest 4 at 14:00). The strongest feeling was overwhelmed at 14:00.')

    def test_quick_mark_is_kept_out_of_ordinary_entries_and_added_to_old_journals(self):
        self.store.add(mood='joy',intensity=3,pressure=1,note='Typed in the bubble.',quick=True,when=datetime.fromisoformat('2026-11-10T09:00:00+05:30'))
        self.assertNotIn('quick',self.store.entries('2026-11-10')[0])
        self.assertEqual([e['quick'] for e in self.store.entries('2026-11-10',with_quick=True)],[1])
        self.store.db.execute('ALTER TABLE entries DROP COLUMN quick');self.store.db.commit();self.store.close()
        self.store=Store(Path(self.tmp.name))
        self.assertEqual(self.store.week_report('2026-11-10')['days'][1]['overall'][1]['text'],'Typed in the bubble.')

    def test_titles_and_table(self):
        self.done('Read | review the manuscript','2026-11-09T10:00:00+05:30');self.done('Email Carlos','2026-11-09T12:00:00+05:30')
        self.done('Yoga','2026-11-15T19:00:00+05:30');self.store.add_todo('Plan the talk')
        report=self.store.week_report('2026-11-12')
        self.assertEqual(week_title(report),'9 to 15 November 2026')
        self.assertEqual(week_title(self.store.week_report('2026-11-30')),'30 November to 6 December 2026')
        self.assertEqual(week_title(self.store.week_report('2026-12-31')),'28 December 2026 to 3 January 2027')
        text=weekly_markdown(report);lines=text.splitlines()
        self.assertIn('| Monday 9 | Tuesday 10 | Wednesday 11 | Thursday 12 | Friday 13 | Saturday 14 | Sunday 15 |',lines)
        self.assertIn('| Read / review the manuscript |  |  |  |  |  | Yoga |',lines)
        self.assertIn('| Email Carlos |  |  |  |  |  |  |',lines)
        self.assertTrue(all(line.count('|')==8 for line in lines if line.startswith('|')))
        self.assertIn('- [ ] Plan the talk',lines);self.assertIn('Tasks finished this week: 3',lines)
        empty=weekly_markdown(self.store.week_report('2026-10-01'))
        self.assertIn('Tasks finished this week: 0',empty)


if __name__=='__main__':unittest.main()
