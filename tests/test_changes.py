import unittest
from opencloud_changes import changes, incremental_plan
A,B,C='a'*64,'b'*64,'c'*64

class Activity(unittest.TestCase):
    def test_counts(self):
        r=changes({'old':A,'edit':A,'same':B},{'new':C,'edit':B,'same':B})
        self.assertEqual(r['counts'],{'added':1,'modified':1,'removed':1})
    def test_privacy_default(self):
        r=changes({}, {'private-name':A})
        self.assertNotIn('private-name',str(r))
        self.assertNotIn(A,str(r))
    def test_explicit_paths(self):
        self.assertEqual(changes({}, {'x':A},include_paths=True)['entries'],[{'path':'x','state':'added'}])
    def test_no_change(self):
        self.assertEqual(changes({'x':A},{'x':A})['counts'],{})
    def test_conflict(self):
        self.assertEqual(changes({'X':A},{'x':A})['counts'],{'path-conflict':2})
    def test_no_rename_assertion(self):
        self.assertEqual(changes({'a':A},{'b':A})['counts'],{'added':1,'removed':1})
    def test_invalid(self):
        with self.assertRaises(ValueError): changes({'../a':A},{})

class Backup(unittest.TestCase):
    def test_new_content(self):
        r=incremental_plan({'a':A},{'a':A,'b':B,'c':B})
        self.assertEqual(r['unique_new_content_objects'],1)
        self.assertEqual(r['actions'],{'stage-new-content':2})
        self.assertEqual(r['unchanged_files'],1)
    def test_existing_content(self):
        r=incremental_plan({'a':A},{'b':A})
        self.assertEqual(r['actions'],{'retain-prior-version':1,'verify-existing-backup-object':1})
        self.assertEqual(r['unique_new_content_objects'],0)
    def test_modified(self):
        r=incremental_plan({'a':A},{'a':B})
        self.assertEqual(r['actions'],{'stage-new-content':1})
    def test_removed(self):
        r=incremental_plan({'a':A},{})
        self.assertEqual(r['actions'],{'retain-prior-version':1})
    def test_conflicts_block(self):
        r=incremental_plan({'X':A},{'x':A,'fresh':B})
        self.assertTrue(r['blocked_by_path_conflicts'])
        self.assertEqual(r['actions'],{'hold-until-conflicts-resolved':1,'resolve-path-conflict':2})
        self.assertEqual(r['unique_new_content_objects'],0)
    def test_empty(self):
        self.assertEqual(incremental_plan({}, {})['actions'],{})
    def test_privacy(self):
        self.assertNotIn('private-file',str(incremental_plan({}, {'private-file':A})))
    def test_explicit_paths(self):
        self.assertEqual(incremental_plan({}, {'a':A},include_paths=True)['entries'],[{'path':'a','action':'stage-new-content'}])
    def test_invalid(self):
        with self.assertRaises(ValueError): incremental_plan({}, {'x':'bad'})
