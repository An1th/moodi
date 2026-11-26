"""Friend codes, friend requests, and hi/hearts between two MOODIs (against a fake server)."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi import friends
from moodi.friends import FriendsClient, FriendsError, parse_command, clean_code, pretty_code
from tests.fake_firebase import FakeFirebase


class FriendsTests(unittest.TestCase):
    def setUp(self):
        self.server=FakeFirebase()
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        (root/'ann').mkdir();(root/'maya').mkdir();(root/'zed').mkdir()
        self.ann=FriendsClient(root/'ann',self.server.transport)
        self.maya=FriendsClient(root/'maya',self.server.transport)
        self.zed=FriendsClient(root/'zed',self.server.transport)
    def tearDown(self):
        self.tmp.cleanup()

    def befriend(self):
        self.ann.turn_on('Ann');self.maya.turn_on('Maya')
        self.ann.add(self.maya.code)
        _,requests=self.maya.sync()
        self.maya.accept(requests[0]['uid'],requests[0]['name'])

    def test_turning_on_gives_a_code_and_remembers_it(self):
        self.assertFalse(self.ann.enabled)
        code=self.ann.turn_on('  Ann   R ')
        self.assertRegex(code,r'^[A-HJ-NP-Z2-9]{6}$')
        self.assertTrue(self.ann.enabled)
        self.assertEqual(self.server.data['codes'][code],self.ann.state['uid'])
        self.assertEqual(self.server.data['users'][self.ann.state['uid']],{'code':code,'name':'Ann R'})
        again=FriendsClient(self.ann.path.parent,self.server.transport)
        self.assertEqual((again.code,again.name,again.enabled),(code,'Ann R',True))
        self.assertEqual(again.turn_on('Annie'),code)                   # same code, new name
        self.assertEqual(self.server.data['users'][self.ann.state['uid']]['name'],'Annie')
        self.assertEqual(len(self.server.data['codes']),1)

    def test_a_taken_code_draws_another(self):
        self.maya.turn_on('Maya')
        codes=iter([self.maya.code,'ABCDEF'])
        original=friends.make_code
        friends.make_code=lambda:next(codes)
        try:code=self.ann.turn_on('Ann')
        finally:friends.make_code=original
        self.assertEqual(code,'ABCDEF')

    def test_request_accept_and_messages_both_ways(self):
        self.ann.turn_on('Ann');self.maya.turn_on('Maya')
        name,accepted=self.ann.add(pretty_code(self.maya.code).lower())
        self.assertEqual((name,accepted),('Maya',False))
        with self.assertRaisesRegex(FriendsError,'not accepted'):
            self.ann.send(self.maya.state['uid'],'hi')
        messages,requests=self.maya.sync()
        self.assertEqual(messages,[])
        self.assertEqual(requests,[{'uid':self.ann.state['uid'],'name':'Ann'}])
        self.maya.accept(self.ann.state['uid'],'Ann')
        self.assertEqual(self.maya.sync()[1],[])
        self.ann.send(self.maya.state['uid'],'hi')
        self.ann.send(self.maya.state['uid'],'hearts')
        messages,_=self.maya.sync()
        self.assertEqual([(m['name'],m['kind']) for m in messages],[('Ann','hi'),('Ann','hearts')])
        self.assertEqual(self.maya.sync()[0],[])                        # read messages are gone
        self.maya.send(self.ann.state['uid'],'hearts')
        self.assertEqual([m['kind'] for m in self.ann.sync()[0]],['hearts'])
        self.assertEqual([f['name'] for f in self.ann.known_friends()],['Maya'])
        self.assertEqual([f['name'] for f in self.maya.known_friends()],['Ann'])

    def test_adding_each_other_accepts_without_a_second_step(self):
        self.ann.turn_on('Ann');self.maya.turn_on('Maya')
        self.ann.add(self.maya.code)
        name,accepted=self.maya.add(self.ann.code)
        self.assertEqual((name,accepted),('Ann',True))
        self.ann.send(self.maya.state['uid'],'hi')
        self.assertEqual(len(self.maya.sync()[0]),1)

    def test_strangers_and_bad_codes(self):
        self.befriend();self.zed.turn_on('Zed')
        with self.assertRaisesRegex(FriendsError,'six letters'):self.ann.add('12')
        with self.assertRaisesRegex(FriendsError,'own friend code'):self.ann.add(self.ann.code)
        with self.assertRaisesRegex(FriendsError,'No MOODI has'):self.ann.add('ZZZZZZ' if self.maya.code!='ZZZZZZ' else 'YYYYYY')
        with self.assertRaisesRegex(FriendsError,'not accepted'):
            self.zed.send(self.maya.state['uid'],'hi')
        with self.assertRaises(FriendsError):self.ann.send(self.maya.state['uid'],'spam')
        self.maya.decline(self.ann.state['uid'])                         # declining nothing is harmless

    def test_decline_and_remove(self):
        self.ann.turn_on('Ann');self.maya.turn_on('Maya')
        self.ann.add(self.maya.code)
        self.maya.decline(self.ann.state['uid'])
        self.assertEqual(self.maya.sync()[1],[])
        with self.assertRaises(FriendsError):self.ann.send(self.maya.state['uid'],'hi')
        self.maya.add(self.ann.code)
        self.ann.accept(self.maya.state['uid'],'Maya')
        self.ann.send(self.maya.state['uid'],'hi')
        self.maya.remove(self.ann.state['uid'])
        with self.assertRaises(FriendsError):self.ann.send(self.maya.state['uid'],'hi')
        self.assertEqual(self.maya.known_friends(),[])
        self.ann.sync()
        self.assertEqual(self.ann.known_friends(),[])                    # removal reaches both sides

    def test_names_refresh_and_find_friend(self):
        self.befriend()
        self.maya.turn_on('Maya Lopez')
        self.ann.sync()
        self.assertEqual(self.ann.find_friend('maya')['name'],'Maya Lopez')
        self.assertEqual(self.ann.find_friend('Lopez')['name'],'Maya Lopez')
        with self.assertRaisesRegex(FriendsError,'not in your friends'):self.ann.find_friend('Bob')

    def test_tokens_refresh_and_file_is_private(self):
        self.ann.turn_on('Ann')
        fresh=FriendsClient(self.ann.path.parent,self.server.transport)
        fresh.sync()
        self.assertIn(('POST',friends.REFRESH.split('?')[0]),self.server.calls)
        data=json.loads(self.ann.path.read_text())
        self.assertNotIn('idToken',json.dumps(data))
        if sys.platform!='win32':
            self.assertEqual(self.ann.path.stat().st_mode&0o777,0o600)

    def test_turn_off_keeps_the_code(self):
        code=self.ann.turn_on('Ann')
        self.ann.turn_off()
        self.assertFalse(self.ann.enabled)
        self.assertEqual(self.ann.turn_on('Ann'),code)

    def test_offline(self):
        self.server.offline=True
        with self.assertRaisesRegex(FriendsError,'internet'):self.ann.turn_on('Ann')
        self.assertFalse(self.ann.enabled)

    def test_parse_command(self):
        self.assertEqual(parse_command('send hi to Maya'),('hi','Maya'))
        self.assertEqual(parse_command('Send hearts to maya lopez!'),('hearts','maya lopez'))
        self.assertEqual(parse_command('MOODI, please send love to Sam.'),('hearts','Sam'))
        self.assertEqual(parse_command('say hello to Ravi'),('hi','Ravi'))
        self.assertIsNone(parse_command('Finished the intro, sending it to Maya tomorrow'))
        self.assertIsNone(parse_command(''))
        self.assertEqual(clean_code(' k7q-3px '),'K7Q3PX')
        self.assertEqual(pretty_code('K7Q3PX'),'K7Q-3PX')


if __name__=='__main__':
    unittest.main()
