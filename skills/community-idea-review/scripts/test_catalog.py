import unittest
from catalog import identity,catalog

class CatalogTests(unittest.TestCase):
    def test_canonical(self):
        a=catalog(["https://github.com/Example/Tool","https://github.com/example/tool.git","https://github.com/example/TOOL/tree/main"])
        self.assertEqual(a["unique_candidates"],1)
        self.assertEqual(a["duplicate_links"],2)
    def test_invalid_hosts(self):
        for url in ("http://github.com/example/tool","https://github.com.evil.invalid/example/tool","https://github.com"+"@"+"evil.invalid/example/tool","https://user"+"@"+"github.com/example/tool","https://github.com/topics/python","https://github.com/example/.."):
            self.assertIsNone(identity(url))
    def test_query_not_exported(self):
        a=catalog(["https://github.com/example/tool?session=private-synthetic"])
        self.assertEqual(a["candidates"][0]["repository"],"https://github.com/example/tool")
        self.assertNotIn("session",str(a))
    def test_pending_not_licensed(self):
        a=catalog(["https://github.com/example/tool"])
        self.assertEqual(a["candidates"][0]["status"],"official_review_required")
    def test_bad_type(self):
        self.assertRaises(ValueError,catalog,{"input":[]})

if __name__=="__main__":
    unittest.main()
