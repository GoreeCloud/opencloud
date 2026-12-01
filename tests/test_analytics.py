import unittest
from opencloud_analytics import storage_summary
from opencloud_mcp import ReadTools, page, bounded_result
from test_inventory import Fixture, row

class Analytics(unittest.TestCase):
    def test_empty(self):
        result=storage_summary([])
        self.assertEqual(result['known_logical_bytes'],0)
        self.assertTrue(result['complete_size_metadata'])
    def test_sizes(self):
        result=storage_summary([row('folder',True),row('empty',size='0'),row('a',size='1048576'),row('b',size='10485760'),row('c',size='104857600')])
        self.assertEqual(result['files'],4)
        self.assertEqual(result['directories'],1)
        self.assertEqual(result['empty_files'],1)
        self.assertEqual(result['known_logical_bytes'],116391936)
        self.assertEqual(len(result['size_buckets']),4)
    def test_unknown(self):
        result=storage_summary([row('x',size=None),row('y',size='-1'),row('z',size='4')])
        self.assertFalse(result['complete_size_metadata'])
        self.assertEqual(result['unknown_size_files'],2)
        self.assertEqual(result['known_logical_bytes'],4)
    def test_duplicate(self):
        with self.assertRaises(ValueError): storage_summary([row('x'),row('x')])
    def test_unknown_type(self):
        with self.assertRaises(ValueError): storage_summary([row('x',known=False)])
    def test_no_paths(self):
        result=storage_summary([row('private-name.txt')])
        self.assertNotIn('private-name',str(result))
    def test_page(self):
        result=page([1,2,3],0,2)
        self.assertEqual(result['items'],[1,2])
        self.assertEqual(result['next_offset'],2)
        self.assertFalse(result['snapshot'])
        self.assertIsNone(page([1,2,3],2,2)['next_offset'])
    def test_page_validation(self):
        for offset,limit in [(-1,1),(0,0),(0,101),(True,2),(501,1)]:
            with self.assertRaises(ValueError): page([],offset,limit)
    def test_metadata_output_limit(self):
        with self.assertRaises(ValueError): bounded_result('x'*131073)
    def test_mcp_inventory(self):
        c=Fixture()
        result=ReadTools(c).inventory(limit=1)
        self.assertEqual(result['total'],3)
        self.assertEqual(len(result['items']),1)
        self.assertTrue(all(call[0]=='list' for call in c.calls))
    def test_mcp_search(self):
        c=Fixture()
        self.assertEqual(ReadTools(c).search_files('ecole')['total'],0)
        self.assertEqual(ReadTools(c).search_files('école','md')['total'],1)
        self.assertTrue(all(call[0]=='list' for call in c.calls))
    def test_mcp_aggregate(self):
        c=Fixture()
        result=ReadTools(c).storage_summary()
        self.assertEqual(result['known_logical_bytes'],4)
        self.assertEqual(result['files'],2)
        self.assertNotIn('Folder',str(result))
        self.assertTrue(all(call[0]=='list' for call in c.calls))
    def test_mcp_rejects_before_scan(self):
        c=Fixture()
        with self.assertRaises(ValueError): ReadTools(c).inventory(limit=101)
        with self.assertRaises(ValueError): ReadTools(c).search_files('')
        self.assertEqual(c.calls,[])
