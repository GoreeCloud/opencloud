import hashlib
import unittest
from opencloud_cli import Client, validate_etag
from opencloud_mcp import ReadTools, TEXT_LIMIT
from test_cli import Fake, Response, ROOT


def xml(path='x', etag='"a"', kind='file'):
    rt = {'file': '<d:resourcetype/>', 'dir': '<d:resourcetype><d:collection/></d:resourcetype>', 'unknown': ''}[kind]
    return f'<d:multistatus xmlns:d="DAV:"><d:response><d:href>/dav/spaces/space/GoreeCloud/{path}</d:href><d:propstat><d:prop>{rt}<d:getetag>{etag}</d:getetag></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response></d:multistatus>'.encode()

class Sequence(Fake):
    def __init__(self, *responses):
        super().__init__(); self.responses = iter(responses)
    def open(self, req, timeout):
        self.requests.append(req); return next(self.responses)

class Enhancements(unittest.TestCase):
    def client(self, f): return Client(ROOT,'u','t',f)
    def test_stat_depth(self):
        f=Fake(207,xml()); self.assertEqual(self.client(f).stat('x')['etag'],'"a"'); self.assertEqual(f.requests[0].get_header('Depth'),'0')
    def test_stat_reject_sibling(self):
        with self.assertRaises(ValueError): self.client(Fake(207,xml('y'))).stat('x')
    def test_list_reject_deep(self):
        with self.assertRaises(ValueError): self.client(Fake(207,xml('x/y/z'))).list('x')
    def test_delete_condition(self):
        f=Sequence(Response(207,xml()),Response(204)); self.client(f).delete('x','"a"',confirmed=True)
        self.assertEqual(f.requests[1].method,'DELETE'); self.assertEqual(f.requests[1].get_header('If-match'),'"a"')
    def test_delete_needs_confirmation(self):
        f=Fake(); self.assertRaises(ValueError,self.client(f).delete,'x','"a"'); self.assertEqual(f.requests,[])
    def test_delete_root_rejected(self):
        f=Fake(); self.assertRaises(ValueError,self.client(f).delete,'','"a"',confirmed=True); self.assertEqual(f.requests,[])
    def test_delete_refuses_directory_and_unknown(self):
        for kind in ('dir','unknown'):
            f=Fake(207,xml(kind=kind)); self.assertRaises(ValueError,self.client(f).delete,'x','"a"',confirmed=True); self.assertEqual(len(f.requests),1)
    def test_delete_refuses_stale(self):
        f=Fake(207,xml()); self.assertRaises(ValueError,self.client(f).delete,'x','"b"',confirmed=True); self.assertEqual(len(f.requests),1)
    def test_etag_reject_control(self):
        for tag in (None,'"a\x00"','"a b"','"a\x7f"','W/"a"','*'):
            self.assertRaises(ValueError,validate_etag,tag)
    def test_sha256(self):
        self.assertEqual(self.client(Fake(200,b'abc')).sha256('x'),hashlib.sha256(b'abc').hexdigest())
    def test_mcp_read(self):
        self.assertEqual(ReadTools(self.client(Fake(200,b'hello'))).read_text('x'),'hello')
    def test_mcp_binary_and_size(self):
        for data in (b'\x00',b'\xff',b'x'*(TEXT_LIMIT+1)):
            self.assertRaises(ValueError,ReadTools(self.client(Fake(200,data))).read_text,'x')
    def test_mcp_no_write(self):
        self.assertFalse(hasattr(ReadTools(self.client(Fake())), 'delete'))
    def test_mcp_path_guard(self):
        f=Fake(200,b'hi'); self.assertRaises(ValueError,ReadTools(self.client(f)).read_text,'../x'); self.assertEqual(f.requests,[])
