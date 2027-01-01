import json
import unittest
from review import evaluate, parse, MAX_INPUT, MAX_FRAME_BYTES

def row(index=1,mark="a",width=720,height=1280,size=100):
    return {"index":index,"width":width,"height":height,"size_bytes":size,"sha256":mark*64}

def doc(rows=None,**kwargs):
    d={"start_index":1,"expected_frame_count":2,"width":720,"height":1280,
       "fps_num":24,"fps_den":1,"frames":[row(),row(2,"b")] if rows is None else rows}
    d.update(kwargs)
    return d

class SequenceTests(unittest.TestCase):
    def test_contiguous_not_certified(self):
        r=evaluate(doc())
        self.assertFalse(r["structural_hold"])
        self.assertFalse(r["actual_files_verified"])
        self.assertFalse(r["visual_quality_certified"])

    def test_duration_fraction(self):
        r=evaluate(doc(fps_num=24000,fps_den=1001))
        self.assertEqual(r["nominal_planned_duration"]["numerator"],1001)
        self.assertEqual(r["nominal_planned_duration"]["denominator"],12000)

    def test_missing_index(self):
        r=evaluate(doc([row(2,"b")]))
        self.assertEqual(r["missing_indices"],[1])
        self.assertTrue(r["structural_hold"])
        self.assertEqual(r["unique_expected_indices_observed"],1)

    def test_empty_manifest(self):
        self.assertEqual(evaluate(doc([]))["missing_indices"],[1,2])

    def test_unexpected_index(self):
        self.assertEqual(evaluate(doc([row(),row(2,"b"),row(3,"c")]))["unexpected_indices"],[3])

    def test_duplicate_indices(self):
        r=evaluate(doc([row(),row(),row(2,"b")]))
        self.assertEqual(r["duplicate_indices"],[1])
        self.assertTrue(r["structural_hold"])
        self.assertFalse(r["content_repeat_review"])

    def test_repeat_hash_distinct_frames(self):
        r=evaluate(doc([row(),row(2)]))
        self.assertFalse(r["structural_hold"])
        self.assertTrue(r["content_repeat_review"])
        self.assertEqual(r["repeated_hash_groups"][0]["indices"],[1,2])

    def test_hash_conflicts(self):
        r=evaluate(doc([row(),row(2,size=99)]))
        self.assertEqual(len(r["contradictory_hash_metadata"]),1)
        self.assertTrue(r["structural_hold"])

    def test_dimension_mismatch(self):
        r=evaluate(doc([row(),row(2,"b",width=1080)]))
        self.assertEqual(r["dimension_mismatch_indices"],[2])

    def test_list_order_not_timeline(self):
        self.assertFalse(evaluate(doc([row(2,"b"),row()]))["structural_hold"])

    def test_zero_based(self):
        r=evaluate(doc([row(0),row(1,"b")],start_index=0))
        self.assertEqual(r["missing_indices"],[])

    def test_bad_frame_fields(self):
        for kw in ({"index":-1},{"width":True},{"size":0},{"size":MAX_FRAME_BYTES+1},{"mark":"G"}):
            with self.assertRaises(ValueError): evaluate(doc([row(**kw)]))

    def test_invalid_expected_bounds(self):
        for kw in ({"expected_frame_count":0},{"fps_den":0},{"fps_num":241},{"start_index":10**9}):
            with self.assertRaises(ValueError): evaluate(doc(**kw))

    def test_no_paths(self):
        item=row()
        item["path"]="/private/frame.png"
        with self.assertRaises(ValueError): evaluate(doc([item]))

    def test_caps_duplicate_keys(self):
        with self.assertRaises(ValueError): parse(b" "*(MAX_INPUT+1))
        with self.assertRaises(ValueError): parse(b'{"frames":[],"frames":[]}')
        with self.assertRaises(ValueError): evaluate(doc([row()]*5001))

    def test_roundtrip(self):
        self.assertEqual(parse(json.dumps(doc()).encode()),evaluate(doc()))

if __name__=="__main__":
    unittest.main()
