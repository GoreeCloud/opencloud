import io
import unittest
from opencloud_cli import Client, NoRedirect, segments, LIMIT

ROOT = 'https://example.invalid/dav/spaces/space/GoreeCloud/'
class Response(io.BytesIO):
    def __init__(self, status, body=b''):
        super().__init__(body); self.status=status; self.headers={}
class Fake:
    def __init__(self, status=201, body=b''):
        self.status=status; self.body=body; self.requests=[]
    def open(self, req, timeout):
        self.requests.append(req); return Response(self.status, self.body)
class Tests(unittest.TestCase):
    def client(self, fake): return Client(ROOT, 'test', 'fake', fake)
    def test_root(self):
        for root in ('http://example.invalid/GoreeCloud/','https://x/Other/','https://x/../GoreeCloud/','https://x/GoreeCloud/?x=1','https://u:p@x/GoreeCloud/'):
            with self.subTest(root=root), self.assertRaises(ValueError): Client(root,'u','t')
    def test_paths(self):
        for path in ('../x','/x','a/../b','a\\b','%2e%2e','a//b','a\n'):
            with self.subTest(path=path), self.assertRaises(ValueError): segments(path)
        self.assertEqual(self.client(Fake()).url('a b/é.md'), ROOT+'a%20b/%C3%A9.md')
    def test_create_only(self):
        f=Fake(); self.client(f).put('x',b'hi'); self.assertEqual(f.requests[0].get_header('If-none-match'), '*')
    def test_replace_condition(self):
        f=Fake(204); self.client(f).put('x',b'hi','"v1"'); self.assertEqual(f.requests[0].get_header('If-match'),'"v1"')
    def test_no_weak_or_wildcard_etag(self):
        for tag in ('*','W/"x"','"a","b"','"a\nb"'):
            with self.assertRaises(ValueError): self.client(Fake()).put('x',b'hi',tag)
    def test_root_writes(self):
        c=self.client(Fake())
        with self.assertRaises(ValueError): c.put('',b'hi')
        with self.assertRaises(ValueError): c.mkdir('')
    def test_redirect_disabled(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},'https://evil.invalid/'))
    def test_propfind(self):
        body=b'<d:multistatus xmlns:d="DAV:"><d:response><d:href>/dav/spaces/space/GoreeCloud/a.md</d:href><d:propstat><d:prop><d:getetag>"v1"</d:getetag></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response></d:multistatus>'
        f=Fake(207,body); self.assertEqual(self.client(f).list()[0]['path'],'a.md'); self.assertEqual(f.requests[0].get_header('Depth'),'1')
    def test_outside_href(self):
        f=Fake(207,b'<d:multistatus xmlns:d="DAV:"><d:response><d:href>/Other/</d:href></d:response></d:multistatus>')
        with self.assertRaises(ValueError): self.client(f).list()
    def test_entity_rejected(self):
        f=Fake(207,b'<!DOCTYPE d [<!ENTITY x "hi">]><d:multistatus xmlns:d="DAV:"/>')
        with self.assertRaises(ValueError): self.client(f).list()
    def test_limit(self):
        with self.assertRaises(ValueError): self.client(Fake()).put('x',b'x'*(LIMIT+1))
    def test_get(self): self.assertEqual(self.client(Fake(200,b'hello')).get('x'),b'hello')
    def test_mkdir(self):
        f=Fake(); self.client(f).mkdir('x'); self.assertEqual(f.requests[0].method,'MKCOL')
if __name__=='__main__': unittest.main()
