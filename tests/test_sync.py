import unittest
from opencloud_sync import plan, duplicates, strict_object, validate
A,B,C='a'*64,'b'*64,'c'*64

class SyncTests(unittest.TestCase):
    def action(self,b,l,r):
        return plan(b,l,r)['entries'][0]['action']
    def test_new_local(self): self.assertEqual(self.action({}, {'x':A}, {}),'review-upload')
    def test_new_remote(self): self.assertEqual(self.action({}, {}, {'x':A}),'review-download')
    def test_local_edit(self): self.assertEqual(self.action({'x':A},{'x':B},{'x':A}),'review-upload')
    def test_remote_edit(self): self.assertEqual(self.action({'x':A},{'x':A},{'x':B}),'review-download')
    def test_both_edit(self): self.assertEqual(self.action({'x':A},{'x':B},{'x':C}),'conflict-edit')
    def test_delete(self): self.assertEqual(self.action({'x':A},{},{'x':A}),'review-deletion')
    def test_delete_edit(self): self.assertEqual(self.action({'x':A},{},{'x':B}),'conflict-delete-edit')
    def test_agreement(self):
        self.assertEqual(self.action({'x':A},{'x':B},{'x':B}),'in-sync')
        self.assertEqual(self.action({'x':A},{},{}),'both-absent')
    def test_case_prefix_collision(self):
        rows=plan({}, {'Folder/a':A}, {'folder/b':B})['entries']
        self.assertTrue(all(r['action']=='conflict-path' for r in rows))
    def test_unicode_collision(self):
        self.assertEqual(plan({}, {'é':A}, {'e\u0301':A})['counts'],{'conflict-path':2})
    def test_file_directory_collision(self):
        self.assertEqual(plan({'a':A},{'a/b':B},{'a':A})['counts'],{'conflict-path':2})
    def test_invalid_manifest(self):
        for x in ({'../x':A},{'':A},{'x':'bad'},[],{'x':None}):
            with self.assertRaises(ValueError): validate(x)
    def test_duplicate_keys(self):
        with self.assertRaises(ValueError): strict_object([('x',A),('x',B)])
    def test_duplicates(self):
        self.assertEqual(duplicates({'z':A,'a':A.upper(),'b':B}),[{'sha256':A,'paths':['a','z']}])
    def test_empty(self): self.assertEqual(plan({}, {}, {})['entries'],[])
