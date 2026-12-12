"""The drawn cast: every feeling, every move, nothing cut off. No window needed."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from moodi.core import MOODS, DEFAULT_SETTINGS, validate_settings
from moodi import characters as ch

SIZE=96


@unittest.skipUnless(ch.pillow_available(),'Pillow is needed to draw frames')
class CastTests(unittest.TestCase):
    def frame(self,pose,view='stage'):
        return ch.render_ops(ch.build_ops(ch.freeze(pose),False,True,view),SIZE)

    def test_every_action_has_a_length_and_changes_the_pose(self):
        self.assertEqual(set(ch.ACTION_MS),{'land','wave','hop','jump','dance','love','turn','lie','getup',
                                            'cloudlie','cloudup','sitdown','standup','stretch','kiss',
                                            'tickle','catch','caught','miss','turnback'})
        for mood in MOODS:
            rest=ch.freeze(ch.idle_pose(ch.rest_pose(mood),0))
            for name in ch.ACTION_MS:
                middle=ch.freeze(ch.action_pose(ch.idle_pose(ch.rest_pose(mood),0),name,.5))
                self.assertNotEqual(rest,middle,f'{mood} {name}')

    def test_no_move_is_cut_off_at_the_window_edge(self):
        for mood in MOODS:
            poses=[ch.action_pose(ch.idle_pose(ch.rest_pose(mood),0),name,i/12) for name in ch.ACTION_MS for i in range(13)]
            poses+=[ch.walk_pose(ch.rest_pose(mood),step,run) for step in range(0,ch.WALK_STEPS,2) for run in (False,True)]
            poses+=[ch.idle_pose(ch.rest_pose(mood),i) for i in range(0,3*ch.IDLE_STEPS,9)]
            for pose in poses:
                left,top,right,bottom=self.frame(pose).getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox()
                self.assertGreater(left,0,mood);self.assertGreater(top,0,mood)
                self.assertLess(right,SIZE,mood);self.assertLess(bottom,SIZE,mood)

    def test_faces_and_rests_fit_and_differ(self):
        self.assertEqual(len(ch.FACES),25)
        for mood in MOODS:
            plain=ch.freeze(ch.idle_pose(ch.rest_pose(mood),0))
            seen=set()
            poses=[]
            for name in ch.FACES:
                pose=ch.expression_pose(ch.idle_pose(ch.rest_pose(mood),0),name,1.0)
                frozen=ch.freeze(pose)
                self.assertNotEqual(frozen,plain,f'{mood} {name}')
                ops=ch.build_ops(frozen,False,True,'stage')
                seen.add(tuple((op[0],op[2]) for op in ops))
                poses.append(pose)
            self.assertEqual(len(seen),len(ch.FACES),f'{mood}: every face looks different')
            resting=[dict(ch.idle_pose(ch.rest_pose(mood),0),sit=1,face='meditate',h1=(-7.8,9),h2=(7.8,9)),
                     dict(ch.idle_pose(ch.rest_pose(mood),0),lie=1,cloud=1,float=ch.CLOUD_FLOAT+4,face='asleep',zz=2)]
            for pose in poses+resting:
                for direction in (1,-1):
                    pose['direction']=direction
                    left,top,right,bottom=self.frame(pose).getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox()
                    self.assertGreater(left,0,mood);self.assertGreater(top,0,mood)
                    self.assertLess(right,SIZE,mood);self.assertLess(bottom,SIZE,mood)
        with self.assertRaises(KeyError):ch.expression_pose(ch.rest_pose('joy'),'grumpy',1)
        self.assertEqual(set(ch.MOOD_FACE),set(MOODS))
        self.assertTrue(set(ch.MOOD_FACE.values())<=set(ch.FACES))

    def test_jump_leaves_the_ground_and_dance_spins_and_winks(self):
        air=ch.action_pose(ch.idle_pose(ch.rest_pose('joy'),0),'jump',.5)
        self.assertGreater(air['jump'],20);self.assertEqual(air['eyes'],ch.EYES_HAPPY)
        spin=[ch.action_pose(ch.idle_pose(ch.rest_pose('calm'),0),'dance',u/100)['direction'] for u in range(67,84)]
        self.assertEqual(set(spin),{1,-1},'The twirl must turn the character around')
        self.assertEqual(ch.action_pose(ch.idle_pose(ch.rest_pose('calm'),0),'dance',.92)['eyes'],ch.EYES_WINK)

    def test_running_is_a_different_gait_from_walking(self):
        for mood in MOODS:
            walk=ch.walk_pose(ch.rest_pose(mood),0);run=ch.walk_pose(ch.rest_pose(mood),0,True)
            self.assertGreater(run['f1'][1],walk['f1'][1]);self.assertGreater(run['tilt'],walk['tilt'])
            self.assertGreater(run['jump'],0)

    def test_walking_is_seen_from_the_side_and_standing_from_the_front(self):
        for mood in MOODS:
            for run in (False,True):
                self.assertEqual(ch.walk_pose(ch.rest_pose(mood),3,run)['profile'],1)
            self.assertEqual(ch.idle_pose(ch.rest_pose(mood),0)['profile'],0)
            for name in ('wave','hop','jump','dance','love'):
                self.assertEqual(ch.action_pose(ch.idle_pose(ch.rest_pose(mood),0),name,.5)['profile'],0,name)
            # Arriving: side-on at first, then the figure turns through the angles in between
            # to face the user. It is never squeezed flat on the way.
            frames=[ch.action_pose(ch.idle_pose(ch.rest_pose(mood),0),'land',i/12) for i in range(13)]
            angles=[f['profile'] for f in frames]
            self.assertGreater(angles[0],.95);self.assertEqual(angles[-1],0)
            self.assertEqual(angles,sorted(angles,reverse=True),'The turn only goes one way')
            self.assertGreaterEqual(sum(1 for a in angles if .1<a<.9),4,'Several in-between views are drawn')
            self.assertTrue(all(f['sx']>=.95 for f in frames),'No squeezing')
            # Leaving: front first, then side.
            leaving=[ch.action_pose(ch.idle_pose(ch.rest_pose(mood),0),'turn',i/10)['profile'] for i in range(11)]
            self.assertEqual((leaving[0],leaving[-1]),(0,1));self.assertEqual(leaving,sorted(leaving))

    def test_side_view_is_a_different_drawing_with_one_eye_side(self):
        for mood in MOODS:
            front=ch.character_image(mood,SIZE,view='stage')
            side=ch.character_image(mood,SIZE,view='stage',profile=1)
            self.assertNotEqual(front.tobytes(),side.tobytes(),mood)
            self.assertNotEqual(side.tobytes(),side.transpose(0).tobytes(),f'{mood}: a side view is not symmetrical')
            left=ch.character_image(mood,SIZE,view='stage',profile=1,direction=-1)
            # Mirror image, up to the odd half-shaded pixel on an edge.
            mask=lambda image:image.getchannel('A').point(lambda v:255 if v>=128 else 0).tobytes()
            differ=sum(1 for x,y in zip(mask(left),mask(side.transpose(0))) if x!=y)
            self.assertLess(differ,SIZE*SIZE*.01,f'{mood}: walking left is the mirror image')
            self.assertGreater(sum(1 for x,y in zip(mask(left),mask(side)) if x!=y),SIZE*SIZE*.01,mood)

    def test_in_between_views_differ_from_both_ends_and_hide_the_far_eye_late(self):
        for mood in MOODS:
            views={angle:ch.character_image(mood,SIZE,view='stage',profile=angle).tobytes() for angle in (0,.25,.5,.75,1)}
            self.assertEqual(len(set(views.values())),5,mood)
        count=lambda angle:sum(1 for op in ch.build_ops(ch.freeze(dict(ch.rest_pose('joy'),profile=angle)))
                               if op[0]=='poly' and op[2]=='white')
        self.assertEqual(count(0),4);self.assertEqual(count(.4),4,'Both eyes still show early in the turn')
        self.assertEqual(count(.8),2);self.assertEqual(count(1),2)

    def test_portrait_fills_the_square_more_than_the_stage(self):
        stage=ch.character_image('calm',SIZE,view='stage').getchannel('A').getbbox()
        portrait=ch.character_image('calm',SIZE).getchannel('A').getbbox()
        self.assertLess(portrait[1],stage[1])
        self.assertGreater(portrait[1],0)

    def test_old_pose_names_still_work(self):
        image=ch.character_image('joy',SIZE,feet_dy=-10,blink=True,h2=(24,-92),look=1)
        self.assertEqual(image.size,(SIZE,SIZE))
        with self.assertRaises(TypeError):
            ch.character_image('joy',SIZE,wings=1)

    def test_outline_rows_match_the_picture(self):
        alpha=ch.character_image('fear',SIZE).getchannel('A').point(lambda a:255 if a>=128 else 0)
        rows=ch.opaque_rectangles(alpha)
        self.assertEqual(sum(w*h for x,y,w,h in rows),sum(1 for v in alpha.tobytes() if v))
        data=alpha.load()
        for x,y,w,h in rows:
            self.assertTrue(data[x,y] and data[x+w-1,y])
            self.assertFalse(x>0 and data[x-1,y]);self.assertFalse(x+w<SIZE and data[x+w,y])


class VisitSettingTests(unittest.TestCase):
    def test_playful_visits_are_on_by_default_and_must_be_true_or_false(self):
        self.assertIs(DEFAULT_SETTINGS['surprise_visits'],True)
        self.assertIs(validate_settings({'surprise_visits':False})['surprise_visits'],False)
        with self.assertRaises(ValueError):
            validate_settings({'surprise_visits':'yes'})


if __name__=='__main__':unittest.main()
