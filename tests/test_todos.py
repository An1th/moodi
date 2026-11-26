"""The to-do list in the journal file, and the four newer feelings."""
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi.core import Store, MOODS, daily_summary
from moodi.comic import FALLBACK, POSES
from moodi import characters as ch


class TodoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name))
    def tearDown(self):
        self.store.close();self.tmp.cleanup()

    def test_add_tick_untick_and_order(self):
        first=self.store.add_todo('  Write   the intro ');second=self.store.add_todo('Email supervisor')
        self.assertEqual([t['text'] for t in self.store.todos()],['Write the intro','Email supervisor'])
        self.assertFalse(any(t['done'] for t in self.store.todos()))
        self.store.set_todo_done(first)
        tasks=self.store.todos()
        self.assertEqual([(t['text'],t['done']) for t in tasks],[('Email supervisor',False),('Write the intro',True)])
        self.store.set_todo_done(first,False)
        self.assertEqual([t['id'] for t in self.store.todos()],[first,second])

    def test_open_tasks_carry_over_and_finished_ones_belong_to_their_day(self):
        old=self.store.add_todo('Old open task',when=datetime.fromisoformat('2026-11-01T09:00:00+05:30'))
        done=self.store.add_todo('Finished yesterday',when=datetime.fromisoformat('2026-11-01T09:00:00+05:30'))
        self.store.set_todo_done(done,True,when=datetime.fromisoformat('2026-11-01T18:00:00+05:30'))
        self.assertEqual([t['id'] for t in self.store.todos('2026-11-02')],[old])
        self.assertEqual([t['text'] for t in self.store.todos_done('2026-11-01')],['Finished yesterday'])
        self.assertEqual(self.store.todos_done('2026-11-02'),[])

    def test_rules_delete_clear_and_backup(self):
        for bad in ('','   ',None,'x'*201):
            with self.assertRaises(ValueError):self.store.add_todo(bad)
        a=self.store.add_todo('A');b=self.store.add_todo('B');c=self.store.add_todo('C')
        self.store.set_todo_done(a);self.store.set_todo_done(b)
        self.store.delete_todo(c)
        self.assertEqual(len(self.store.backup()['todos']),2)
        self.assertEqual(self.store.clear_done_todos(),2)
        self.assertEqual(self.store.todos(),[])

    def test_list_survives_reopening_and_old_journals_gain_the_table(self):
        self.store.add_todo('Keep me');self.store.db.execute('DROP TABLE todos');self.store.close()
        self.store=Store(Path(self.tmp.name))
        self.assertEqual(self.store.todos(),[])
        self.store.add_todo('Keep me');self.store.close()
        self.store=Store(Path(self.tmp.name))
        self.assertEqual([t['text'] for t in self.store.todos()],['Keep me'])

    def test_finished_tasks_appear_in_the_daily_summary(self):
        tasks=[{'text':'Submit the form','done':True}]
        self.assertIn('- [x] Submit the form',daily_summary('2026-11-02',[],tasks))
        self.assertNotIn('Tasks finished',daily_summary('2026-11-02',[]))
        self.store.add(mood='productive',intensity=4,pressure=2,when=datetime.fromisoformat('2026-11-02T10:00:00+05:30'))
        text=daily_summary('2026-11-02',self.store.entries('2026-11-02'),tasks)
        self.assertIn('## Tasks finished',text);self.assertIn('Productive',text)


class NewFeelingTests(unittest.TestCase):
    NEW={'motivated':'Motivated','demotivated':'Demotivated','productive':'Productive','unproductive':'Unproductive'}

    def test_four_feelings_are_complete(self):
        self.assertEqual(len(MOODS),12)
        for key,feeling in self.NEW.items():
            self.assertEqual(MOODS[key][0],feeling)
            self.assertIn(key,ch.HAIR);self.assertIn(key,ch.STYLE);self.assertIn(key,FALLBACK);self.assertIn(key,POSES)
        self.assertEqual(set(ch.STYLE),set(MOODS));self.assertEqual(len({m[2] for m in MOODS.values()}),12,'Each feeling has its own colour')

    @unittest.skipUnless(ch.pillow_available(),'Pillow is needed to draw frames')
    def test_each_new_feeling_has_its_own_face_and_comic_pose(self):
        pictures={key:ch.character_image(key,96).tobytes() for key in MOODS}
        self.assertEqual(len(set(pictures.values())),12)
        for key in self.NEW:
            self.assertEqual(ch.character_image(key,96,**POSES[key]).size,(96,96))

    def test_a_new_feeling_can_be_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp))
            for key in self.NEW:store.add(mood=key,intensity=3,pressure=1)
            self.assertEqual(store.latest()['mood'],'unproductive');store.close()


if __name__=='__main__':unittest.main()
