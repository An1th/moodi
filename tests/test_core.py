from datetime import datetime
from pathlib import Path
import json
import tempfile
import unittest
from moodi.core import Store, Schedule, daily_summary

class JournalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.folder=Path(self.temp.name)
        self.store=Store(self.folder)
    def tearDown(self):
        self.store.close()
        self.temp.cleanup()
    def add(self, **kwargs):
        values=dict(mood='joy',intensity=3,pressure=2,when=datetime.fromisoformat('2026-11-02T10:00:00+05:30'))
        values.update(kwargs)
        return self.store.add(**values)
    def test_survives_reopening_unicode(self):
        self.add(note='A small win 🌸\nSecond line',idea='<idea> α + β',topic='Paper',progress='Drafted section 1')
        self.store.close();self.store=Store(self.folder)
        e=self.store.entries('2026-11-02')[0]
        self.assertEqual(e['note'],'A small win 🌸\nSecond line')
        self.assertEqual(e['idea'],'<idea> α + β')
        self.assertEqual(e['timestamp'],'2026-11-02T10:00:00+05:30')
    def test_invalid_values_do_not_write(self):
        for override in ({'mood':'fake'},{'pressure':-1},{'pressure':6},{'intensity':0},{'intensity':6},{'pressure':True},{'topic':'x'*161},{'idea':'x'*10001}):
            with self.assertRaises(ValueError):self.add(**override)
        self.assertEqual(self.store.days(),[])
    def test_pressure_zero_is_allowed(self):
        self.add(pressure=0)
        self.store.close();self.store=Store(self.folder)
        self.assertEqual(self.store.entries('2026-11-02')[0]['pressure'],0)
        self.assertIn('0/5',daily_summary('2026-11-02',self.store.entries('2026-11-02')))
    def test_days_are_separate(self):
        self.add(note='Evening note',when=datetime.fromisoformat('2026-11-02T23:59:00+05:30'))
        self.add(note='Tomorrow note',when=datetime.fromisoformat('2026-11-03T00:01:00+05:30'))
        text=daily_summary('2026-11-02',self.store.entries('2026-11-02'))
        self.assertIn('Evening note',text);self.assertNotIn('Tomorrow note',text)
        self.assertEqual(self.store.days(),['2026-11-03','2026-11-02'])
    def test_summary_includes_issue_ideas_progress_pressure(self):
        self.add(mood='anxiety',pressure=5,topic='Deadline',note='Waiting for feedback',idea='Try a smaller experiment')
        self.add(mood='joy',pressure=1,topic='Deadline',progress='Finished draft',when=datetime.fromisoformat('2026-11-02T16:30:00+05:30'))
        text=daily_summary('2026-11-02',self.store.entries('2026-11-02'))
        for expected in ('average 3.0/5','range 1–5/5','Overwhelmed → Happy','### Deadline','Waiting for feedback','Try a smaller experiment','Finished draft','16:30','Full timeline'):
            self.assertIn(expected,text)
    def test_empty_day(self):
        text=daily_summary('2026-11-02',[])
        self.assertIn('No check-ins recorded',text);self.assertNotIn('average',text)
    def test_delete_only_selected(self):
        first=self.add(note='First');self.add(note='Second');self.store.delete(first)
        self.assertEqual([e['note'] for e in self.store.entries('2026-11-02')],['Second'])
    def test_settings(self):
        self.assertEqual(self.store.settings()['summary_time'],'20:00')
        self.store.save_settings({'interval_minutes':30,'paused':True})
        for values in ({'interval_minutes':0},{'summary_time':'8 PM'},{'paused':'false'}):
            with self.assertRaises(ValueError):self.store.save_settings(values)
        self.assertEqual(self.store.settings()['interval_minutes'],30)
        self.assertTrue(self.store.settings()['paused'])
    def test_backup_serializes(self):
        self.add(note='Context',idea='Idea',progress='Progress')
        result=json.loads(json.dumps(self.store.backup(),ensure_ascii=False))
        self.assertEqual(result['entries'][0]['idea'],'Idea')
        self.assertEqual(result['entries'][0]['progress'],'Progress')

class ScheduleTests(unittest.TestCase):
    def test_interval_snooze(self):
        s=Schedule(60,now=100)
        self.assertFalse(s.due(now=3699));self.assertTrue(s.due(now=3700))
        s.reset(minutes=10,now=3700)
        self.assertFalse(s.due(now=4299));self.assertTrue(s.due(now=4300))
        s.reset(now=4300);self.assertEqual(s.remaining(now=4300),3600)
    def test_sleep_no_burst(self):
        s=Schedule(60,now=0)
        self.assertTrue(s.due(now=30000))
        s.reset(now=30000);self.assertFalse(s.due(now=30001))
    def test_summary_eight_once_and_pause(self):
        settings={'summary_time':'20:00','paused':False,'last_summary_day':''}
        self.assertFalse(Schedule.summary_due(settings,datetime(2026,11,2,19,59)))
        self.assertTrue(Schedule.summary_due(settings,datetime(2026,11,2,20,0)))
        settings['last_summary_day']='2026-11-02'
        self.assertFalse(Schedule.summary_due(settings,datetime(2026,11,2,23,0)))
        self.assertTrue(Schedule.summary_due(settings,datetime(2026,11,3,20,0)))
        settings['paused']=True
        self.assertFalse(Schedule.summary_due(settings,datetime(2026,11,3,20,0)))

if __name__=='__main__':unittest.main()
