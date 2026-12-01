import unittest
import urllib.error
from opencloud_cli import Client
from test_cli import Fake, Response, ROOT
from test_enhancements import Sequence

BASE = '/dav/spaces/space/GoreeCloud/'
def prop(body, status='200 OK'):
    return f'<d:propstat><d:prop>{body}</d:prop><d:status>HTTP/1.1 {status}</d:status></d:propstat>'
def resource(path, *props):
    return f'<d:response><d:href>{path}</d:href>{"".join(props)}</d:response>'
def xml(*resources):
    return ('<d:multistatus xmlns:d="DAV:" xmlns:x="urn:other">' + ''.join(resources) + '</d:multistatus>').encode()

class Metadata(unittest.TestCase):
    def client(self, *responses):
        return Client(ROOT, 'u', 't', Sequence(*responses))
    def test_split_propstats(self):
        c = self.client(Response(207, xml(resource(BASE+'x', prop('<d:resourcetype/>'), prop('<d:getetag>"a"</d:getetag>'), prop('<d:getcontentlength/>','404 Not Found')))))
        r = c.stat('x')
        self.assertTrue(r['type_known'])
        self.assertEqual(r['etag'], '"a"')
        self.assertIsNone(r['size'])
    def test_empty_href(self):
        c = self.client(Response(207,xml(resource('',prop('<d:resourcetype/>')))))
        self.assertRaises(ValueError,c.stat)
    def test_traversal_href(self):
        c = self.client(Response(207,xml(resource(BASE+'../GoreeCloud/x',prop('<d:resourcetype/>')))))
        self.assertRaises(ValueError,c.stat,'x')
    def test_duplicate_response(self):
        r = resource(BASE+'x',prop('<d:resourcetype/>'))
        c = self.client(Response(207,xml(r,r)))
        self.assertRaises(ValueError,c.list)
    def test_duplicate_property(self):
        r = resource(BASE+'x',prop('<d:getetag>"a"</d:getetag>'),prop('<d:getetag>"b"</d:getetag>'))
        self.assertRaises(ValueError,self.client(Response(207,xml(r))).stat,'x')
    def test_unknown_resource_type(self):
        r = resource(BASE+'x',prop('<d:resourcetype><x:other/></d:resourcetype><d:getetag>"a"</d:getetag>'))
        c = self.client(Response(207,xml(r)))
        self.assertRaises(ValueError,c.delete,'x','"a"',confirmed=True)
        self.assertEqual(len(c.opener.requests),1)
    def test_doctor(self):
        root = resource(BASE,prop('<d:resourcetype><d:collection/></d:resourcetype>'))
        file = resource(BASE+'README.md',prop('<d:resourcetype/>'))
        c = self.client(Response(207,xml(root)),Response(207,xml(file)))
        self.assertEqual(c.doctor(['README.md']),{'root':'directory','files':{'README.md':'file'}})
        self.assertTrue(all(r.method=='PROPFIND' and r.get_header('Depth')=='0' for r in c.opener.requests))
    def test_doctor_rejects_nested(self):
        c = self.client()
        self.assertRaises(ValueError,c.doctor,['nested/x'])
        self.assertEqual(c.opener.requests,[])
    def test_doctor_refuses_file_root(self):
        c = self.client(Response(207,xml(resource(BASE,prop('<d:resourcetype/>')))))
        self.assertRaises(ValueError,c.doctor)

if __name__ == '__main__': unittest.main()
