#!/usr/bin/env python3
"""Root-scoped WebDAV helper. No dependencies beyond Python 3.10+."""
import argparse
import base64
import getpass
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DAV = '{DAV:}'
LIMIT = 8 * 1024 * 1024
PROPS = b'''<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/><d:getetag/><d:getcontentlength/><d:getlastmodified/></d:prop></d:propfind>'''

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def segments(path):
    if not isinstance(path, str) or path.startswith('/') or '\\' in path:
        raise ValueError('Use a relative path inside GoreeCloud')
    if path == '':
        return []
    parts = path.split('/')
    if any(not p or p in ('.', '..') or '%' in p or any(ord(c) < 32 or ord(c) == 127 for c in p) for p in parts):
        raise ValueError('Invalid or ambiguous path segment')
    return parts


def validate_etag(etag):
    if (not isinstance(etag, str) or len(etag) < 2 or etag[0] != '"' or etag[-1] != '"'
            or any(not (ord(c) == 33 or 35 <= ord(c) <= 126) for c in etag[1:-1])):
        raise ValueError('Expected a single quoted strong ASCII ETag')


class Client:
    def __init__(self, root, username, token, opener=None):
        u = urllib.parse.urlsplit(root)
        if (u.scheme != 'https' or not u.hostname or u.username or u.password or u.query or u.fragment
                or not u.path.endswith('/GoreeCloud/') or any(ord(c) < 33 for c in root)):
            raise ValueError('Root must be an HTTPS WebDAV folder URL ending in /GoreeCloud/')
        decoded = urllib.parse.unquote(u.path)
        if any(p in ('.', '..') for p in decoded.split('/')) or '\\' in decoded or '%' in decoded or any(ord(c) < 32 for c in decoded):
            raise ValueError('Ambiguous root URL')
        if not username or ':' in username or not token:
            raise ValueError('A username and app token are required')
        self.root = root
        self.authorization = 'Basic ' + base64.b64encode(f'{username}:{token}'.encode()).decode()
        self._injected_transport = opener is not None
        self.opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def url(self, path):
        return self.root + '/'.join(urllib.parse.quote(p, safe='') for p in segments(path))

    def require_mutation_transport(self):
        """Live writes are withheld: conditional create/delete are not reliable on all servers.

        Explicitly injected transports support synthetic protocol fixtures only;
        this is not a server authorization boundary. Never inject a live opener.
        """
        if not self._injected_transport:
            raise ValueError('Live writes unavailable in this prototype; use the qualified operator client')

    def request(self, method, path='', data=None, headers=None, expected=(200,)):
        if method not in ('GET', 'HEAD', 'PROPFIND'):
            self.require_mutation_transport()
        req = urllib.request.Request(self.url(path), data=data, method=method,
                                     headers={'Authorization': self.authorization, **(headers or {})})
        with self.opener.open(req, timeout=30) as response:
            if response.status not in expected:
                raise ValueError(f'Unexpected HTTP status {response.status}')
            body = response.read(LIMIT + 1)
            if len(body) > LIMIT:
                raise ValueError('Response exceeds 8 MiB limit')
            return body, response.headers

    def _properties(self, path, depth):
        body, _ = self.request('PROPFIND', path, PROPS, {'Depth': str(depth), 'Content-Type': 'application/xml'}, (207,))
        if b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper() or b'\x00' in body:
            raise ValueError('Unsupported XML declaration or encoding')
        tree = ET.fromstring(body)
        if tree.tag != DAV+'multistatus':
            raise ValueError('Unexpected WebDAV response')
        result = []
        root = urllib.parse.urlsplit(self.root)
        base = urllib.parse.unquote(root.path).rstrip('/') + '/'
        seen = set()
        for r in tree.findall(DAV+'response'):
            href = r.findtext(DAV+'href', '')
            if not href or any(ord(c) < 33 or ord(c) == 127 for c in href):
                raise ValueError('Missing or invalid DAV href')
            raw_path = urllib.parse.urlsplit(href).path
            decoded_path = urllib.parse.unquote(raw_path)
            if any(part in ('.', '..') for part in decoded_path.split('/')) or '\\' in decoded_path:
                raise ValueError('Ambiguous DAV href')
            u = urllib.parse.urlsplit(urllib.parse.urljoin(self.root, href))
            p = urllib.parse.unquote(u.path)
            if u.scheme != root.scheme or u.netloc != root.netloc or u.query or u.fragment or not (p == base.rstrip('/') or p.startswith(base)):
                raise ValueError('Unexpected href outside configured root')
            relative = p[len(base):].rstrip('/') if p.startswith(base) else ''
            parts = segments(relative)
            requested = segments(path)
            if parts[:len(requested)] != requested or len(parts) > len(requested) + depth:
                raise ValueError('Unexpected href outside requested depth')
            if relative in seen:
                raise ValueError('Duplicate DAV resource')
            seen.add(relative)
            properties = {}
            for ps in r.findall(DAV+'propstat'):
                if ps.findtext(DAV+'status', '').split()[1:2] != ['200']:
                    continue
                prop = ps.find(DAV+'prop')
                if prop is None:
                    continue
                for child in prop:
                    if child.tag in properties:
                        raise ValueError('Duplicate DAV property')
                    properties[child.tag] = child
            if not properties:
                raise ValueError('Resource has no successful DAV properties')
            rt = properties.get(DAV+'resourcetype')
            # Unknown resource types must never be treated as ordinary files.
            known = rt is not None and (len(rt) == 0 or rt.find(DAV+'collection') is not None)
            def value(name):
                el = properties.get(DAV+name)
                return el.text if el is not None else None
            result.append({'path': relative,
                           'directory': rt is not None and rt.find(DAV+'collection') is not None,
                           'etag': value('getetag'), 'size': value('getcontentlength'),
                           'modified': value('getlastmodified'), 'type_known': known})
        return result

    def list(self, path=''):
        return self._properties(path, 1)

    def stat(self, path=''):
        rows = self._properties(path, 0)
        if len(rows) != 1 or rows[0]['path'] != path:
            raise ValueError('Missing or ambiguous resource metadata')
        return rows[0]

    def doctor(self, filenames=()):
        """Check the root and selected immediate children without reading file content."""
        for name in filenames:
            if len(segments(name)) != 1:
                raise ValueError('Doctor accepts immediate-child filenames only')
        root = self.stat()
        if not root['type_known'] or not root['directory']:
            raise ValueError('Configured DAV root is not a verified directory')
        report = {'root': 'directory', 'files': {}}
        for name in filenames:
            try:
                info = self.stat(name)
                report['files'][name] = ('file' if info['type_known'] and not info['directory']
                                          else 'unexpected-resource-type')
            except urllib.error.HTTPError as exc:
                report['files'][name] = 'http-' + str(exc.code)
        return report

    def sha256(self, path):
        return hashlib.sha256(self.get(path)).hexdigest()

    def delete(self, path, etag, *, confirmed=False):
        self.require_mutation_transport()
        if not confirmed or not segments(path):
            raise ValueError('Explicit confirmation and a non-root path are required')
        validate_etag(etag)
        info = self.stat(path)
        if not info['type_known'] or info['directory'] or info['etag'] != etag:
            raise ValueError('Resource is not a verified file with the expected ETag')
        self.request('DELETE', path, headers={'If-Match': etag}, expected=(204,))

    def get(self, path):
        if not segments(path): raise ValueError('A file path is required')
        return self.request('GET', path)[0]

    def put(self, path, data, etag=None):
        self.require_mutation_transport()
        if not segments(path): raise ValueError('Cannot write the root')
        if len(data) > LIMIT: raise ValueError('Upload exceeds 8 MiB limit')
        if etag is not None: validate_etag(etag)
        headers = {'Content-Type': 'application/octet-stream', **({'If-Match': etag} if etag is not None else {'If-None-Match': '*'})}
        self.request('PUT', path, data, headers, (200, 201, 204))

    def mkdir(self, path):
        self.require_mutation_transport()
        if not segments(path): raise ValueError('Cannot create the root')
        self.request('MKCOL', path, expected=(201,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=os.environ.get('OPENCLOUD_DAV_ROOT'))
    parser.add_argument('--username', default=os.environ.get('OPENCLOUD_USERNAME'))
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('inventory', 'search', 'manifest', 'storage'):
        inv = sub.add_parser(action)
        inv.add_argument('--max-entries',type=int,default=2000)
        inv.add_argument('--max-depth',type=int,default=16)
        if action == 'search':
            inv.add_argument('query'); inv.add_argument('--extension')
        if action == 'manifest':
            inv.add_argument('--max-bytes',type=int,default=64*1024*1024)
            inv.add_argument('--confirm-read-all',action='store_true')
    ls = sub.add_parser('list'); ls.add_argument('path', nargs='?', default='')
    get = sub.add_parser('get'); get.add_argument('path'); get.add_argument('destination')
    stream = sub.add_parser('download'); stream.add_argument('path'); stream.add_argument('destination')
    stream.add_argument('--max-bytes', type=int, default=1024**3); stream.add_argument('--sha256'); stream.add_argument('--etag')
    resum = sub.add_parser('resume-download'); resum.add_argument('path'); resum.add_argument('destination')
    resum.add_argument('--etag', required=True); resum.add_argument('--sha256', required=True)
    resum.add_argument('--max-bytes',type=int,default=1024**3); resum.add_argument('--resume',action='store_true')
    up = sub.add_parser('upload'); up.add_argument('path'); up.add_argument('source')
    up.add_argument('--max-bytes', type=int, default=1024**3); up.add_argument('--etag')
    up.add_argument('--confirm', action='store_true')
    put = sub.add_parser('put'); put.add_argument('path'); put.add_argument('source'); put.add_argument('--etag')
    mk = sub.add_parser('mkdir'); mk.add_argument('path')
    st = sub.add_parser('stat'); st.add_argument('path', nargs='?', default='')
    doctor = sub.add_parser('doctor'); doctor.add_argument('filenames', nargs='*')
    sha = sub.add_parser('sha256'); sha.add_argument('path')
    rm = sub.add_parser('delete'); rm.add_argument('path'); rm.add_argument('--etag', required=True); rm.add_argument('--confirm', action='store_true')
    a = parser.parse_args()
    if a.action in ('put', 'upload', 'mkdir', 'delete'):
        print('Live writes unavailable in this prototype; use the qualified operator client.', file=sys.stderr)
        return 2
    try:
        if not a.root or not a.username: raise ValueError('Set OPENCLOUD_DAV_ROOT and OPENCLOUD_USERNAME')
        if a.action == 'manifest' and not a.confirm_read_all:
            raise ValueError('Explicit consent to read every file is required')
        token = os.environ.get('OPENCLOUD_APP_TOKEN') or getpass.getpass('OpenCloud app token: ')
        c = Client(a.root, a.username, token)
        if a.action == 'list': print(json.dumps(c.list(a.path), ensure_ascii=True, indent=2))
        elif a.action in ('inventory','search','manifest','storage'):
            from opencloud_inventory import remote_inventory, remote_manifest, find_files, manifest_bytes
            opts = dict(max_entries=a.max_entries,max_depth=a.max_depth)
            if a.action == 'manifest':
                print(manifest_bytes(remote_manifest(c,max_bytes=a.max_bytes,**opts)))
            else:
                rows = remote_inventory(c,**opts)
                if a.action == 'search':
                    rows = find_files(rows,a.query,extension=a.extension)
                if a.action == 'storage':
                    from opencloud_analytics import storage_summary
                    rows = storage_summary(rows)
                print(json.dumps(rows,ensure_ascii=True,indent=2))
        elif a.action == 'get':
            data = c.get(a.path)
            with open(a.destination, 'xb') as f: f.write(data)
        elif a.action == 'download':
            from opencloud_transfer import download
            print(json.dumps(download(c, a.path, a.destination, max_bytes=a.max_bytes,
                                      expected_sha256=a.sha256, etag=a.etag)))
        elif a.action == 'resume-download':
            from opencloud_resume import resumable_download
            print(json.dumps(resumable_download(c,a.path,a.destination,etag=a.etag,
                  expected_sha256=a.sha256,max_bytes=a.max_bytes,resume=a.resume)))
        elif a.action == 'upload':
            from opencloud_transfer import upload
            print(json.dumps(upload(c, a.path, a.source, max_bytes=a.max_bytes,
                                    etag=a.etag, confirmed=a.confirm)))
        elif a.action == 'put':
            with open(a.source, 'rb') as f: data = f.read(LIMIT+1)
            c.put(a.path, data, a.etag)
        elif a.action == 'mkdir': c.mkdir(a.path)
        elif a.action == 'stat': print(json.dumps(c.stat(a.path), ensure_ascii=True, indent=2))
        elif a.action == 'doctor':
            report = c.doctor(a.filenames)
            print(json.dumps(report, ensure_ascii=True, indent=2))
            if any(state != 'file' for state in report['files'].values()):
                return 1
        elif a.action == 'sha256': print(c.sha256(a.path))
        elif a.action == 'delete': c.delete(a.path, a.etag, confirmed=a.confirm)
    except urllib.error.HTTPError as exc:
        print(f'OpenCloud request failed: HTTP {exc.code}', file=sys.stderr); return 1
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f'Operation failed ({type(exc).__name__}); check configuration, path, and permissions.', file=sys.stderr); return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
