import unittest
from opencloud_recovery import verify_backup
A,B='a'*64,'b'*64
class Recovery(unittest.TestCase):
    def test_match(self):
        self.assertTrue(verify_backup({'x':A},{'x':A})['matches_manifest'])
    def test_missing(self):
        self.assertEqual(verify_backup({'x':A},{})['issues'],[{'path':'x','state':'missing'}])
    def test_extra(self):
        self.assertEqual(verify_backup({}, {'x':A})['issues'],[{'path':'x','state':'unexpected'}])
    def test_digest(self):
        self.assertEqual(verify_backup({'x':A},{'x':B})['issues'],[{'path':'x','state':'digest-mismatch'}])
    def test_conflict(self):
        r=verify_backup({'X':A},{'x':A})
        self.assertFalse(r['matches_manifest'])
        self.assertTrue(all(x['state']=='path-conflict' for x in r['issues']))
    def test_no_digests_in_report(self):
        self.assertNotIn(A,str(verify_backup({'x':A},{})))
    def test_invalid(self):
        with self.assertRaises(ValueError): verify_backup({'../x':A},{})
