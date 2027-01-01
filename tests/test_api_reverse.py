import importlib.util
import json
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("api_infer",Path(__file__).resolve().parents[1]/"skills/api-reverse-engineer/scripts/infer.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def row(route="/items/{item_id}",method="GET",status=200,req=None,res=None):
    return {"route":route,"method":method,"status":status,"request_fields":req if req is not None else {},"response_fields":res if res is not None else {"title":"string"}}
def doc(*rows,scope="owned_test"):
    return {"version":1,"scope":scope,"observations":list(rows)}
class TestInference(unittest.TestCase):
    def test_distinct_status(self):
        d=m.infer(doc(row(),row(status=404,res={"message":"string"})))
        self.assertEqual(d["route_method_count"],1)
        self.assertEqual([x["status"] for x in d["endpoints"][0]["observed_statuses"]],[200,404])
        self.assertFalse(d["live_contract_verified"])
    def test_methods_separate(self):
        self.assertEqual(m.infer(doc(row(),row(method="POST")))["route_method_count"],2)
    def test_variance_and_missing(self):
        d=m.infer(doc(row(res={"amount":"integer"}),row(res={"amount":"number"}),row(res={})))
        f=d["endpoints"][0]["observed_statuses"][0]["response_fields"]["amount"]
        self.assertEqual(f["observations_missing"],1);self.assertTrue(f["multiple_observed_types"])
    def test_shapes_keep_presence(self):
        d=m.infer(doc(row(req={"count":"integer"}),row(req={"count":"integer"})))
        f=d["endpoints"][0]["observed_statuses"][0]["request_fields"]["count"]
        self.assertEqual(f["observations_present"],2);self.assertFalse(f["multiple_observed_types"])
    def test_invalid_scope(self):
        with self.assertRaises(ValueError):m.infer(doc(row(),scope="unknown"))
    def test_routes_no_raw_identifiers(self):
        for path in ("https://example.com/items","/users/124","/items?q=a","/../items","/items//child","/tokens"):
            with self.subTest(path=path),self.assertRaises(ValueError):m.infer(doc(row(route=path)))
    def test_no_secret_fields(self):
        for field in ("accessToken","emailAddress","api_key","authorization","cookie"):
            with self.subTest(field=field),self.assertRaises(ValueError):m.infer(doc(row(req={field:"string"})))
    def test_no_values(self):
        with self.assertRaises(ValueError):m.infer(doc(row(res={"count":12})))
    def test_unknown_field(self):
        r=row();r["headers"]={};self.assertRaises(ValueError,m.infer,doc(r))
    def test_invalid_method_status(self):
        for r in (row(method="TRACE"),row(status=0),row(status=True),row(status=600)):
            with self.assertRaises(ValueError):m.infer(doc(r))
    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError):m.parse(b'{"version":1,"version":1}')
    def test_nonfinite_json(self):
        with self.assertRaises(ValueError):m.parse(b'{"version":NaN}')
    def test_bounds(self):
        for d in (doc(),doc(*[row()]*501),doc(row(req={f"f{i}":"null" for i in range(41)}))):
            with self.assertRaises(ValueError):m.infer(d)
    def test_root_route(self):
        self.assertEqual(m.infer(doc(row(route="/")))["endpoints"][0]["route_template"],"/")
    def test_permissioned(self):
        self.assertFalse(m.infer(doc(row(),scope="permissioned_test"))["network_used"])
if __name__ == "__main__":unittest.main()
