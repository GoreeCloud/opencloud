"""MCP stdio integration test with synthetic data only; no network requests."""
import asyncio
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from opencloud_mcp import build_server

class Fixture:
    def list(self, path):
        if path != '':
            raise ValueError('Invalid fixture path')
        return [{'path':'','directory':True,'type_known':True},self.stat('example.txt')]
    def stat(self, path):
        if path != 'example.txt':
            raise ValueError('Invalid fixture path')
        return {'path': path, 'directory': False, 'etag': '"test"', 'size': '5', 'type_known': True}
    def get(self, path):
        self.stat(path)
        return b'hello'
    def sha256(self, path):
        return hashlib.sha256(self.get(path)).hexdigest()

@unittest.skipUnless(importlib.util.find_spec('mcp'), 'Install the pinned MCP SDK for protocol tests')
class Protocol(unittest.TestCase):
    def test_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        async def exercise():
            params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).resolve()), '--serve'])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = (await session.list_tools()).tools
                    self.assertEqual({t.name for t in tools}, {'list_files', 'file_metadata', 'read_text', 'file_sha256', 'inventory', 'search_files', 'storage_summary'})
                    self.assertTrue(all(t.annotations and t.annotations.read_only_hint and t.annotations.destructive_hint is False for t in tools))
                    for name, args, expected in [
                        ('list_files', {}, 'example.txt'),
                        ('file_metadata', {'path': 'example.txt'}, 'example.txt'),
                        ('read_text', {'path': 'example.txt'}, 'hello'),
                        ('file_sha256', {'path': 'example.txt'}, hashlib.sha256(b'hello').hexdigest()),
                        ('inventory', {}, 'example.txt'),
                        ('search_files', {'query':'example','extension':'txt'}, 'example.txt'),
                        ('storage_summary', {}, 'known_logical_bytes'),
                    ]:
                        result = await session.call_tool(name, args)
                        self.assertFalse(result.is_error)
                        self.assertIn(expected, str(result))
                    error = await session.call_tool('read_text', {'path': '../outside'})
                    self.assertTrue(error.is_error)
                    self.assertNotIn('Invalid fixture path', str(error))
        asyncio.run(asyncio.wait_for(exercise(), timeout=20))

if __name__ == '__main__':
    if '--serve' in sys.argv:
        build_server(Fixture()).run()
    else:
        unittest.main()
