from datetime import datetime
from pathlib import Path
import io
import json
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError, URLError
from moodi.core import Store
from moodi.insights import scene_prompt_local, template_scene, image_prompt, reflection_markdown, IMAGE_STYLE, PROMPT_NOTE
from moodi.insights import build_payload, fingerprint, generate, generate_local, local_models, tidy_reflection, validate_reflection
from moodi.cards import card_data, default_caption, render_card
from moodi.comic import comic_groups, captions_for, panel_info, render_comic, FALLBACK


def entries():
    return [dict(id=i,timestamp=f'2026-11-02T{9+i:02}:00:00+05:30',local_day='2026-11-02',mood=m,
                 intensity=3,pressure=p,topic='SECRET PROJECT',note='PRIVATE FEELING',idea='PRIVATE IDEA',progress='PRIVATE PROGRESS')
            for i,(m,p) in enumerate([('joy',2),('anxiety',5),('calm',2),('joy',1)])]

RESULT={'reflection':'You recorded a mix of feelings. Context was not shared.',
        'patterns':['Pressure was higher at one check-in.'],
        'next_step':'Consider a short break if it would help.',
        'caption':'My feelings held a team meeting. Everyone had opinions.'}

class ReportTests(unittest.TestCase):
    def test_private_notes_excluded_by_default(self):
        data=json.dumps(build_payload('2026-11-02',entries()))
        self.assertNotIn('SECRET',data);self.assertNotIn('PRIVATE',data)
        self.assertNotIn('topic',data);self.assertIn('pressure',data)
        self.assertEqual(build_payload('2026-11-02',entries())['idea_entries'],4)
    def test_explicit_context_inclusion(self):
        data=build_payload('2026-11-02',entries(),True)
        self.assertTrue(data['context_shared'])
        self.assertEqual(data['checkins'][0]['topic'],'SECRET PROJECT')
        self.assertEqual(data['checkins'][0]['idea'],'PRIVATE IDEA')
    def test_card_data_never_contains_notes(self):
        data=card_data('2026-11-02',entries())
        text=json.dumps(data)
        self.assertNotIn('PRIVATE',text);self.assertNotIn('SECRET',text)
        self.assertEqual(data['moods']['joy'],2)
        self.assertEqual(len(data['pressure']),4)
    def test_render_png_dimensions_empty_day_and_long_caption(self):
        try:from PIL import Image
        except ImportError:self.skipTest('Pillow not installed')
        for rows,story in ((entries(),False),(entries(),True),([],False)):
            im=render_card(card_data('2026-11-02',rows),caption='W'*180,story=story)
            self.assertEqual(im.size,(1080,1920 if story else 1350))
            output=io.BytesIO();im.save(output,format='PNG');output.seek(0)
            with Image.open(output) as loaded:loaded.verify()
    def test_no_pressure_chart_and_empty_caption(self):
        try:import PIL
        except ImportError:self.skipTest('Pillow not installed')
        im=render_card(card_data('2026-11-02',entries()),caption='',show_pressure=False)
        self.assertEqual(im.mode,'RGB')
    def test_reflection_validation(self):
        self.assertEqual(validate_reflection(RESULT)['caption'],RESULT['caption'])
        for bad in ({}, {'reflection':'fake'}, {**RESULT,'patterns':'wrong'},{**RESULT,'caption':'x'*181}):
            with self.assertRaises(ValueError):validate_reflection(bad)
    def test_mocked_request_uses_exact_preview_and_does_not_store_key(self):
        data=build_payload('2026-11-02',entries())
        raw={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(RESULT)}]}]}
        response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps(raw).encode()
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            factory.return_value.open.return_value=response
            result=generate(data,'dummy-test-key')
            request=factory.return_value.open.call_args.args[0]
            body=json.loads(request.data)
            self.assertEqual(request.full_url,'https://api.openai.com/v1/responses')
            self.assertFalse(body['store'])
            self.assertEqual(json.loads(body['input']),data)
            self.assertNotIn('dummy-test-key',request.data.decode())
            self.assertEqual(result,RESULT)
    def test_missing_key_no_network(self):
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            with self.assertRaises(ValueError):generate(build_payload('2026-11-02',entries()),'')
            factory.assert_not_called()
    def test_offline_and_auth_failures_are_readable(self):
        for error,expected in [(URLError('offline'),'connection'),(HTTPError('url',401,'bad',{},None),'authorize')]:
            with patch('moodi.insights.urllib.request.build_opener') as factory:
                factory.return_value.open.side_effect=error
                with self.assertRaisesRegex(ValueError,expected):generate(build_payload('2026-11-02',entries()),'dummy')
    def test_reflection_cache_invalidates_on_journal_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp))
            try:
                first=store.add(mood='joy',intensity=2,pressure=2,when=datetime(2026,11,2,9))
                rows=store.entries('2026-11-02');stamp=fingerprint(rows)
                store.save_reflection('2026-11-02',stamp,RESULT,'test-model',False)
                self.assertIsNotNone(store.reflection('2026-11-02',stamp))
                self.assertIsNone(store.reflection('2026-11-02','changed'))
                store.add(mood='calm',intensity=2,pressure=1,when=datetime(2026,11,2,11))
                self.assertIsNone(store.reflection('2026-11-02',stamp))
                stamp=fingerprint(store.entries('2026-11-02'))
                store.save_reflection('2026-11-02',stamp,RESULT,'test-model',True)
                store.delete(first)
                self.assertIsNone(store.reflection('2026-11-02',stamp))
            finally:store.close()

if __name__=='__main__':unittest.main()


class LocalModelTests(unittest.TestCase):
    def reply(self,content):
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps({'message':{'role':'assistant','content':content},'done':True}).encode()
        return response
    def test_local_request_goes_to_ollama_only(self):
        data=build_payload('2026-11-02',entries(),True)
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            factory.return_value.open.return_value=self.reply(json.dumps(RESULT))
            result=generate_local(data,'llama3.2',base='http://127.0.0.1:11434')
            request=factory.return_value.open.call_args.args[0]
            body=json.loads(request.data)
            self.assertEqual(request.full_url,'http://127.0.0.1:11434/api/chat')
            self.assertNotIn('Authorization',request.headers)
            self.assertEqual(body['model'],'llama3.2');self.assertFalse(body['stream'])
            self.assertEqual(json.loads(body['messages'][1]['content']),data)
            self.assertEqual(result,RESULT)
    def test_local_retries_once_after_bad_json(self):
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            factory.return_value.open.side_effect=[self.reply('not json'),self.reply(json.dumps(RESULT))]
            self.assertEqual(generate_local(build_payload('2026-11-02',entries()),'llama3.2'),RESULT)
            self.assertEqual(factory.return_value.open.call_count,2)
    def test_local_errors_are_readable(self):
        cases=[(URLError('refused'),'not running'),(HTTPError('url',404,'missing',{},None),'ollama pull llama3.2')]
        for error,expected in cases:
            with patch('moodi.insights.urllib.request.build_opener') as factory:
                factory.return_value.open.side_effect=error
                with self.assertRaisesRegex(ValueError,expected):generate_local(build_payload('2026-11-02',entries()),'llama3.2')
    def test_tidy_fixes_small_shape_slips(self):
        fixed=tidy_reflection({**RESULT,'patterns':'One pattern.','caption':'word '*60})
        self.assertEqual(validate_reflection(fixed)['patterns'],['One pattern.'])
        self.assertLessEqual(len(fixed['caption']),141)
    def test_local_models_lists_installed(self):
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps({'models':[{'name':'llama3.2:latest'},{'name':'gemma3:4b'}]}).encode()
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            factory.return_value.open.return_value=response
            self.assertEqual(local_models(),['gemma3:4b','llama3.2:latest'])
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            factory.return_value.open.side_effect=URLError('refused')
            with self.assertRaisesRegex(ValueError,'not running'):local_models()


class ComicTests(unittest.TestCase):
    def test_groups_cover_every_checkin_in_order(self):
        rows=entries()*3
        for n in range(0,len(rows)+1):
            groups=comic_groups(rows[:n])
            self.assertEqual(len(groups),min(4,n))
            self.assertEqual([e for g in groups for e in g],rows[:n])
    def test_payload_lists_panels_for_captions(self):
        data=build_payload('2026-11-02',entries())
        self.assertEqual([p['panel'] for p in data['panels']],[1,2,3,4])
        self.assertEqual(data['panels'][1]['feelings'],['Overwhelmed'])
    def test_panel_captions_kept_or_dropped(self):
        good=validate_reflection(tidy_reflection({**RESULT,'panel_captions':['One','Two','x'*90]}))
        self.assertEqual(good['panel_captions'][:2],['One','Two'])
        self.assertLessEqual(len(good['panel_captions'][2]),61)
        self.assertNotIn('panel_captions',validate_reflection({**RESULT,'panel_captions':'nope'}))
    def test_captions_fall_back_per_feeling(self):
        panels=[panel_info(g) for g in comic_groups(entries())]
        self.assertEqual(captions_for(panels,None),[FALLBACK[p['mood']] for p in panels])
        report={'result':{**RESULT,'panel_captions':['a','b','c','d']}}
        self.assertEqual(captions_for(panels,report),['a','b','c','d'])
        report={'result':{**RESULT,'panel_captions':['only one']}}
        self.assertEqual(captions_for(panels,report),[FALLBACK[p['mood']] for p in panels])
    def test_comic_renders_for_any_day_size(self):
        try:from PIL import Image
        except ImportError:self.skipTest('Pillow not installed')
        rows=entries()*2
        for n in (0,1,2,3,4,8):
            for story in (False,True):
                im=render_comic('2026-11-02',rows[:n],None,story)
                self.assertEqual(im.size,(1080,1920 if story else 1350))
        report={'result':{**RESULT,'panel_captions':['W'*60]*4}}
        self.assertEqual(render_comic('2026-11-02',rows[:4],report).mode,'RGB')


class PaintTests(unittest.TestCase):
    PNG=b'\x89PNG\r\n\x1a\n'+b'0'*20
    def reply(self,obj):
        response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps(obj).encode();return response
    def test_scene_comes_from_local_model_with_appearance(self):
        data=build_payload('2026-11-02',entries(),True)
        with patch('moodi.insights.urllib.request.build_opener') as factory:
            factory.return_value.open.return_value=self.reply({'message':{'content':json.dumps({'scene':'A cosy desk scene with papers and tea by a window.'})}})
            scene=scene_prompt_local(data,'a woman with curly hair')
            request=factory.return_value.open.call_args.args[0]
            self.assertTrue(request.full_url.endswith('/api/chat'))
            sent=json.loads(json.loads(request.data)['messages'][1]['content'])
            self.assertEqual(sent['appearance'],'a woman with curly hair')
            self.assertIn('cosy desk',scene)
    def test_template_scene_without_ai(self):
        text=template_scene(build_payload('2026-11-02',entries()),'')
        self.assertIn('desk',text);self.assertNotIn('SECRET',text);self.assertNotIn('PRIVATE',text)
    def test_prompt_of_the_day_is_the_scene_plus_the_style_and_sits_under_the_reflection(self):
        prompt=image_prompt('  A cosy desk scene\nwith papers and tea by a window. ')
        self.assertTrue(prompt.startswith('Create an image of this scene. A cosy desk scene with papers and tea by a window.'))
        self.assertTrue(prompt.endswith(IMAGE_STYLE))
        report={'result':{**RESULT,'image_prompt':prompt},'includes_notes':True,'model':'llama3.2 (local)'}
        text=reflection_markdown(report)
        self.assertLess(text.index('### A small next step'),text.index('### Prompt of the day'))
        self.assertLess(text.index('### Prompt of the day'),text.index('Generated with'))
        self.assertIn(PROMPT_NOTE,text);self.assertIn(prompt,text)
        plain=reflection_markdown({'result':RESULT,'includes_notes':True,'model':'llama3.2 (local)'})
        self.assertNotIn('Prompt of the day',plain,'A reflection saved before this version still shows')

    def test_nothing_in_moodi_contacts_an_image_service(self):
        import moodi.insights as insights, moodi.report_ui as report_ui
        self.assertFalse(hasattr(insights,'generate_image'));self.assertFalse(hasattr(report_ui,'PaintWindow'))
        source=Path(insights.__file__).read_text(encoding='utf-8')+Path(report_ui.__file__).read_text(encoding='utf-8')
        self.assertNotIn('images/generations',source)

