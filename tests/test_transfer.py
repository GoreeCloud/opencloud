import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from opencloud_cli import Client
from opencloud_transfer import download, CHUNK
from test_cli import Fake, Response, ROOT


class StreamingResponse(Response):
    def __init__(self, data, headers, status=200):
        super().__init__(status, data)
        self.headers = headers
        self.read_sizes = []
    def read(self, n=-1):
        self.read_sizes.append(n)
        if n < 0 or n > CHUNK:
            raise AssertionError('Unbounded read')
        return super().read(n)

class Stream(Fake):
    def __init__(self, response):
        super().__init__()
        self.response = response
    def open(self, req, timeout):
        self.requests.append(req)
        return self.response

class Transfers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.dest = self.directory / 'file'
    def client(self, response):
        return Client(ROOT, 'user', 'fake', Stream(response))
    def assert_clean(self):
        self.assertEqual(list(self.directory.iterdir()), [])
    def test_large_stream(self):
        data = b'x' * (9 * 1024 * 1024)
        r = StreamingResponse(data, {'Content-Length': str(len(data))})
        result = download(self.client(r), 'file', self.dest)
        self.assertEqual(result, {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
        self.assertEqual(self.dest.read_bytes(),data)
        self.assertGreater(len(r.read_sizes),1)
        self.assertEqual(list(self.directory.iterdir()),[self.dest])
    def test_truncated(self):
        with self.assertRaises(ValueError):
            download(self.client(StreamingResponse(b'x',{'Content-Length':'2'})), 'file', self.dest)
        self.assert_clean()
    def test_excess(self):
        with self.assertRaises(ValueError):
            download(self.client(StreamingResponse(b'xx',{'Content-Length':'1'})), 'file', self.dest)
        self.assert_clean()
    def test_size_limit(self):
        c = self.client(StreamingResponse(b'xx',{'Content-Length':'2'}))
        with self.assertRaises(ValueError):
            download(c,'file',self.dest,max_bytes=1)
        self.assert_clean()
    def test_digest_without_length(self):
        data=b'hello'
        expected=hashlib.sha256(data).hexdigest()
        self.assertEqual(download(self.client(StreamingResponse(data,{})), 'file',self.dest,expected_sha256=expected)['sha256'],expected)
    def test_no_length_or_digest(self):
        with self.assertRaises(ValueError):
            download(self.client(StreamingResponse(b'x',{})),'file',self.dest)
        self.assert_clean()
    def test_digest_mismatch(self):
        with self.assertRaises(ValueError):
            download(self.client(StreamingResponse(b'x',{'Content-Length':'1'})),'file',self.dest,expected_sha256='0'*64)
        self.assert_clean()
    def test_existing_destination(self):
        self.dest.write_bytes(b'original')
        c=self.client(StreamingResponse(b'x',{'Content-Length':'1'}))
        with self.assertRaises(FileExistsError): download(c,'file',self.dest)
        self.assertEqual(self.dest.read_bytes(),b'original')
        self.assertEqual(c.opener.requests,[])
    def test_racing_destination(self):
        import os
        original=os.link
        def race(src,dst):
            self.dest.write_bytes(b'other')
            original(src,dst)
        with patch('opencloud_transfer.os.link',side_effect=race):
            with self.assertRaises(FileExistsError):
                download(self.client(StreamingResponse(b'x',{'Content-Length':'1'})),'file',self.dest)
        self.assertEqual(self.dest.read_bytes(),b'other')
        self.assertEqual(list(self.directory.iterdir()),[self.dest])
    def test_etag(self):
        c=self.client(StreamingResponse(b'x',{'Content-Length':'1','ETag':'"a"'}))
        download(c,'file',self.dest,etag='"a"')
        self.assertEqual(c.opener.requests[0].get_header('If-match'),'"a"')
    def test_bad_response(self):
        for r in (StreamingResponse(b'x',{'Content-Length':'1'},206),StreamingResponse(b'x',{'Content-Length':'1','Content-Encoding':'gzip'}),StreamingResponse(b'x',{'Content-Length':'1','Content-Range':'bytes 0-0/2'})):
            with self.assertRaises(ValueError): download(self.client(r),'file',self.dest)
            self.assert_clean()
    def test_etag_mismatch(self):
        with self.assertRaises(ValueError):
            download(self.client(StreamingResponse(b'x',{'Content-Length':'1','ETag':'"b"'})),'file',self.dest,etag='"a"')
        self.assert_clean()
    def test_root_rejected(self):
        c=self.client(StreamingResponse(b'x',{'Content-Length':'1'}))
        with self.assertRaises(ValueError): download(c,'',self.dest)
        self.assertEqual(c.opener.requests,[])
        self.assert_clean()
