import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from opencloud_cli import Client
from opencloud_transfer import upload, CHUNK
from test_cli import Fake, Response, ROOT
from test_enhancements import xml

class Wire(Fake):
    def __init__(self):
        super().__init__()
        self.body=None
    def open(self, req, timeout):
        self.requests.append(req)
        if req.method=='PROPFIND': return Response(207,xml())
        pieces=[]
        while True:
            data=req.data.read(CHUNK)
            if not data: break
            pieces.append(data)
        self.body=b''.join(pieces)
        return Response(201)

@unittest.skipUnless(hasattr(os,'O_NOFOLLOW'),'POSIX safe file opening required')
class UploadTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.source=Path(self.temp.name)/'source'
        self.source.write_bytes(b'hello')
        self.wire=Wire()
        self.client=Client(ROOT,'u','fake',self.wire)
    def test_large_snapshot(self):
        data=b'x'*(9*1024*1024)
        self.source.write_bytes(data)
        r=upload(self.client,'x',self.source,confirmed=True)
        self.assertEqual(r['bytes'],len(data))
        self.assertEqual(r['sha256'],hashlib.sha256(data).hexdigest())
        self.assertFalse(r['remote_integrity_verified'])
        self.assertEqual(self.wire.body,data)
        req=self.wire.requests[0]
        self.assertEqual(req.get_header('Content-length'),str(len(data)))
        self.assertEqual(req.get_header('If-none-match'),'*')
    def test_update(self):
        upload(self.client,'x',self.source,etag='"a"',confirmed=True)
        self.assertEqual([r.method for r in self.wire.requests],['PROPFIND','PUT'])
        self.assertEqual(self.wire.requests[1].get_header('If-match'),'"a"')
    def test_stale(self):
        with self.assertRaises(ValueError): upload(self.client,'x',self.source,etag='"b"',confirmed=True)
        self.assertEqual([r.method for r in self.wire.requests],['PROPFIND'])
    def test_confirm(self):
        with self.assertRaises(ValueError): upload(self.client,'x',self.source)
        self.assertEqual(self.wire.requests,[])
    def test_limit(self):
        with self.assertRaises(ValueError): upload(self.client,'x',self.source,max_bytes=1,confirmed=True)
        self.assertEqual(self.wire.requests,[])
    def test_symlink(self):
        alias=self.source.with_name('link'); alias.symlink_to(self.source)
        with self.assertRaises(OSError): upload(self.client,'x',alias,confirmed=True)
        self.assertEqual(self.wire.requests,[])
    def test_root(self):
        with self.assertRaises(ValueError): upload(self.client,'',self.source,confirmed=True)
        self.assertEqual(self.wire.requests,[])
    def test_empty_file(self):
        self.source.write_bytes(b'')
        self.assertEqual(upload(self.client,'x',self.source,confirmed=True)['bytes'],0)
        self.assertEqual(self.wire.requests[0].get_header('Content-length'),'0')
