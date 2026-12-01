import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from opencloud_resume import resumable_download
from test_cli import Response

class Fixture:
    authorization='Basic fake'
    def __init__(self,data=b'abcdef'):
        self.data=data
        self.opener=self
        self.calls=[]
        self.etag='"a"'
        self.fail=None
        self.bad=None
    def stat(self,path):
        return {'type_known':True,'directory':False,'etag':self.etag,'size':str(len(self.data))}
    def url(self,path): return 'https://example.invalid/GoreeCloud/'+path
    def open(self,req,timeout):
        self.calls.append(req)
        if self.fail==len(self.calls): raise OSError('interruption')
        first,last=map(int,req.get_header('Range')[6:].split('-'))
        body=self.data[first:last+1]
        r=Response(206,body)
        r.headers={'Content-Range':f'bytes {first}-{last}/{len(self.data)}','Content-Length':str(len(body)),'ETag':self.etag}
        if self.bad: self.bad(r)
        return r

@unittest.skipUnless(hasattr(os,'O_NOFOLLOW'),'POSIX required')
class Resume(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest=Path(self.tmp.name)/'file'
        self.partial=self.dest.with_name('file.opencloud-part')
        self.c=Fixture()
        self.digest=hashlib.sha256(self.c.data).hexdigest()
        self.addCleanup(patch.stopall)
        patch('opencloud_resume.RANGE_BYTES',3).start()
    def run_download(self,**kwargs):
        return resumable_download(self.c,'file',self.dest,etag='"a"',expected_sha256=self.digest,**kwargs)
    def test_complete(self):
        result=self.run_download()
        self.assertEqual(self.dest.read_bytes(),b'abcdef')
        self.assertEqual(result['resumed_bytes'],0)
        self.assertFalse(self.partial.exists())
        self.assertEqual([r.get_header('Range') for r in self.c.calls],['bytes=0-2','bytes=3-5'])
    def test_interrupt_resume(self):
        self.c.fail=2
        with self.assertRaises(OSError): self.run_download()
        self.assertEqual(self.partial.read_bytes(),b'abc')
        self.assertFalse(self.dest.exists())
        self.c.fail=None
        result=self.run_download(resume=True)
        self.assertEqual(result['resumed_bytes'],3)
        self.assertEqual(self.dest.read_bytes(),b'abcdef')
        self.assertEqual(self.c.calls[-1].get_header('Range'),'bytes=3-5')
    def test_range_ignored(self):
        self.c.bad=lambda r:setattr(r,'status',200)
        with self.assertRaises(ValueError): self.run_download()
        self.assertEqual(self.partial.stat().st_size,0)
        self.assertFalse(self.dest.exists())
    def test_bad_content_range(self):
        self.c.bad=lambda r:r.headers.update({'Content-Range':'bytes 1-3/6'})
        with self.assertRaises(ValueError): self.run_download()
        self.assertFalse(self.dest.exists())
    def test_etag_change(self):
        self.c.bad=lambda r:r.headers.update({'ETag':'"b"'})
        with self.assertRaises(ValueError): self.run_download()
        self.assertFalse(self.dest.exists())
    def test_wrong_digest(self):
        self.digest='0'*64
        with self.assertRaises(ValueError): self.run_download()
        self.assertTrue(self.partial.exists())
        self.assertFalse(self.dest.exists())
    def test_existing_partial_needs_resume(self):
        self.partial.touch(mode=0o600)
        with self.assertRaises(FileExistsError): self.run_download()
        self.assertEqual(self.c.calls,[])
    def test_symlink(self):
        self.partial.symlink_to(self.dest)
        with self.assertRaises(OSError): self.run_download(resume=True)
        self.assertFalse(self.dest.exists())
    def test_public_partial(self):
        self.partial.touch(mode=0o644)
        with self.assertRaises(ValueError): self.run_download(resume=True)
        self.assertEqual(self.c.calls,[])
    def test_existing_dest(self):
        self.dest.write_bytes(b'old')
        with self.assertRaises(FileExistsError): self.run_download()
        self.assertEqual(self.dest.read_bytes(),b'old')
    def test_limit(self):
        with self.assertRaises(ValueError): self.run_download(max_bytes=1)
        self.assertFalse(self.partial.exists())
    def test_empty(self):
        self.c.data=b''; self.digest=hashlib.sha256(b'').hexdigest()
        self.assertEqual(self.run_download()['bytes'],0)
        self.assertEqual(self.c.calls,[])
