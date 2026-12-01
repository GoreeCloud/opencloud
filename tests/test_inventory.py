import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from opencloud_inventory import local_manifest, remote_inventory, remote_manifest, find_files, manifest_bytes

H=lambda b:hashlib.sha256(b).hexdigest()

@unittest.skipUnless(hasattr(os,'O_NOFOLLOW'),'POSIX required')
class Local(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def test_nested(self):
        (self.root/'a').mkdir()
        (self.root/'a'/'b').write_bytes(b'hi')
        (self.root/'empty').write_bytes(b'')
        self.assertEqual(local_manifest(self.root),{'a/b':H(b'hi'),'empty':H(b'')})
    def test_symlink(self):
        (self.root/'a').write_bytes(b'x')
        (self.root/'link').symlink_to(self.root/'a')
        with self.assertRaises(ValueError): local_manifest(self.root)
    def test_directory_symlink(self):
        (self.root/'a').mkdir()
        (self.root/'link').symlink_to(self.root/'a',target_is_directory=True)
        with self.assertRaises(ValueError): local_manifest(self.root)
    def test_fifo(self):
        os.mkfifo(self.root/'pipe')
        with self.assertRaises(ValueError): local_manifest(self.root)
    def test_depth(self):
        (self.root/'a').mkdir()
        with self.assertRaises(ValueError): local_manifest(self.root,max_depth=0)
    def test_entries(self):
        (self.root/'a').touch(); (self.root/'b').touch()
        with self.assertRaises(ValueError): local_manifest(self.root,max_entries=1)
    def test_bytes(self):
        (self.root/'a').write_bytes(b'xx')
        with self.assertRaises(ValueError): local_manifest(self.root,max_bytes=1)
    def test_empty(self): self.assertEqual(local_manifest(self.root),{})
    def test_root_symlink(self):
        (self.root/'real').mkdir(); (self.root/'link').symlink_to(self.root/'real')
        with self.assertRaises(OSError): local_manifest(self.root/'link')

def row(path,directory=False,tag='"a"',size='2',known=True):
    return dict(path=path,directory=directory,etag=tag,size=size,type_known=known,modified=None)

class Fixture:
    def __init__(self):
        self.dirs={'':[row('',True),row('Folder',True),row('top.txt')],
                   'Folder':[row('Folder',True),row('Folder/École.MD')]}
        self.calls=[]
        self.tag='"a"'
        self.body=b'hi'
        self.change=False
    def list(self,path):
        self.calls.append(('list',path))
        return self.dirs[path]
    def request(self,method,path,headers=None):
        self.calls.append((method,path,headers))
        if self.change:
            self.dirs[''][2]=row('top.txt',tag='"changed"')
        return self.body,{'ETag':self.tag}

class Remote(unittest.TestCase):
    def test_inventory(self):
        c=Fixture()
        self.assertEqual([r['path'] for r in remote_inventory(c)],['Folder','Folder/École.MD','top.txt'])
        self.assertEqual(c.calls,[('list',''),('list','Folder')])
    def test_search(self):
        c=Fixture()
        self.assertEqual([r['path'] for r in find_files(remote_inventory(c),'e\u0301cole',extension='md')],['Folder/École.MD'])
    def test_missing_self(self):
        c=Fixture(); c.dirs['Folder'].pop(0)
        with self.assertRaises(ValueError): remote_inventory(c)
    def test_unknown(self):
        c=Fixture(); c.dirs[''].append(row('unknown',known=False))
        with self.assertRaises(ValueError): remote_inventory(c)
    def test_duplicate(self):
        c=Fixture(); c.dirs[''].append(row('top.txt'))
        with self.assertRaises(ValueError): remote_inventory(c)
    def test_depth(self):
        with self.assertRaises(ValueError): remote_inventory(Fixture(),max_depth=0)
    def test_entries(self):
        with self.assertRaises(ValueError): remote_inventory(Fixture(),max_entries=1)
    def test_wrong_parent(self):
        c=Fixture(); c.dirs['Folder'].append(row('other.txt'))
        with self.assertRaises(ValueError): remote_inventory(c)
    def test_manifest(self):
        c=Fixture()
        self.assertEqual(remote_manifest(c),{'Folder/École.MD':H(b'hi'),'top.txt':H(b'hi')})
        self.assertTrue(all(x[2]['If-Match']=='"a"' for x in c.calls if x[0]=='GET'))
    def test_manifest_stale(self):
        c=Fixture(); c.tag='"b"'
        with self.assertRaises(ValueError): remote_manifest(c)
    def test_manifest_truncated(self):
        c=Fixture(); c.body=b'h'
        with self.assertRaises(ValueError): remote_manifest(c)
    def test_manifest_changed(self):
        c=Fixture(); c.change=True
        with self.assertRaises(ValueError): remote_manifest(c)
    def test_manifest_limit(self):
        with self.assertRaises(ValueError): remote_manifest(Fixture(),max_bytes=1)
    def test_manifest_weak_etag(self):
        c=Fixture(); c.dirs['Folder'][1]=row('Folder/École.MD',tag='W/"a"')
        with self.assertRaises(ValueError): remote_manifest(c)
    def test_manifest_serialization(self):
        self.assertEqual(manifest_bytes({'x':H(b'hi')}),'{"x":"'+H(b'hi')+'"}')
