import contextlib
import io
import unittest
from unittest.mock import patch
from opencloud_cli import Client, main
from opencloud_transfer import upload
from test_cli import ROOT

class LiveWriteGate(unittest.TestCase):
    def setUp(self):
        self.client=Client(ROOT,'fixture','dummy')
        self.block=patch.object(self.client.opener,'open',side_effect=AssertionError('network must not be used'))
        self.wire=self.block.start()
        self.addCleanup(self.block.stop)
    def test_put(self):
        with self.assertRaises(ValueError): self.client.put('x',b'x')
        self.wire.assert_not_called()
    def test_delete(self):
        with self.assertRaises(ValueError): self.client.delete('x','"a"',confirmed=True)
        self.wire.assert_not_called()
    def test_mkdir(self):
        with self.assertRaises(ValueError): self.client.mkdir('x')
        self.wire.assert_not_called()
    def test_upload(self):
        with self.assertRaises(ValueError): upload(self.client,'x','unused',confirmed=True)
        self.wire.assert_not_called()
    def test_generic_mutations(self):
        for method in ('PUT','DELETE','MKCOL','MOVE','COPY','PATCH','POST','LOCK'):
            with self.assertRaises(ValueError): self.client.request(method,'x')
        self.wire.assert_not_called()
    def test_cli_before_credentials(self):
        for args in (['put','x','file'],['mkdir','x'],['upload','x','file','--confirm'],['delete','x','--etag','"a"','--confirm']):
            with patch('sys.argv',['opencloud_cli.py',*args]),patch('opencloud_cli.getpass.getpass',side_effect=AssertionError('unexpected credential prompt')),contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(),2)
