"""Bounded WebDAV transfers. No third-party dependencies."""
import hashlib
import hmac
import os
from pathlib import Path
import re
import tempfile
import stat
import urllib.request

from opencloud_cli import segments, validate_etag

CHUNK = 256 * 1024
DEFAULT_MAX_BYTES = 1024 ** 3


def download(client, path, destination, *, max_bytes=DEFAULT_MAX_BYTES,
             expected_sha256=None, etag=None):
    """Stream a complete file into a private temporary file, then publish without overwriting.

    A Content-Length or independently supplied expected digest is required.
    Range responses and non-identity encodings are rejected. No automatic retries.
    """
    if not segments(path):
        raise ValueError('A file path is required')
    if not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError('Positive byte limit required')
    if expected_sha256 is not None:
        if not isinstance(expected_sha256, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', expected_sha256):
            raise ValueError('Expected a SHA-256 hex digest')
        expected_sha256 = expected_sha256.lower()
    if etag is not None:
        validate_etag(etag)
    dest = Path(destination)
    if os.path.lexists(dest):
        raise FileExistsError('Destination exists')
    headers = {'Authorization': client.authorization, 'Accept-Encoding': 'identity'}
    if etag is not None:
        headers['If-Match'] = etag
    req = urllib.request.Request(client.url(path), method='GET', headers=headers)
    temporary = None
    digest = hashlib.sha256()
    received = 0
    try:
        with client.opener.open(req, timeout=30) as response:
            if response.status != 200 or response.headers.get('Content-Range') is not None:
                raise ValueError('Expected a full-file response')
            if response.headers.get('Content-Encoding', 'identity').lower().strip() != 'identity':
                raise ValueError('Unsupported response encoding')
            if etag is not None and response.headers.get('ETag') != etag:
                raise ValueError('Response ETag does not match')
            length = response.headers.get('Content-Length')
            if length is not None:
                if not re.fullmatch(r'[0-9]{1,20}', length):
                    raise ValueError('Invalid Content-Length')
                length = int(length)
                if length > max_bytes:
                    raise ValueError('File exceeds configured byte limit')
            elif expected_sha256 is None:
                raise ValueError('Missing Content-Length and expected digest')
            with tempfile.NamedTemporaryFile(mode='wb', prefix='.opencloud-', dir=dest.parent, delete=False) as out:
                temporary = out.name
                while True:
                    block = response.read(CHUNK)
                    if not block:
                        break
                    received += len(block)
                    if received > max_bytes or (length is not None and received > length):
                        raise ValueError('Transfer exceeded declared or configured size')
                    digest.update(block)
                    out.write(block)
                if length is not None and received != length:
                    raise ValueError('Incomplete response')
                actual = digest.hexdigest()
                if expected_sha256 is not None and not hmac.compare_digest(actual, expected_sha256):
                    raise ValueError('SHA-256 mismatch')
                out.flush()
                os.fsync(out.fileno())
        # Same-directory hard link is atomic and fails if the destination already exists.
        # Do not fall back to a potentially overwriting rename on unsupported filesystems.
        os.link(temporary, dest)
        return {'bytes': received, 'sha256': actual}
    finally:
        if temporary is not None:
            os.unlink(temporary)


def upload(client, path, source, *, max_bytes=DEFAULT_MAX_BYTES, etag=None, confirmed=False):
    """Send a private, bounded snapshot of a regular file using a conditional PUT.

    Synthetic injected transports only; live writes are withheld. No retries:
    a transport failure may mean the remote write actually succeeded.
    """
    client.require_mutation_transport()
    if not confirmed or not segments(path):
        raise ValueError('Explicit confirmation and a non-root file path are required')
    if not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError('Positive byte limit required')
    if etag is not None:
        validate_etag(etag)
    # Fail closed on hosts that cannot refuse a final-component symlink.
    if not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_NONBLOCK'):
        raise ValueError('Safe upload source opening is unsupported on this host')
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(source, flags), 'rb') as src:
        before = os.fstat(src.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
            raise ValueError('Source must be a regular file within the byte limit')
        digest = hashlib.sha256()
        count = 0
        with tempfile.TemporaryFile(mode='w+b') as snapshot:
            while True:
                block = src.read(CHUNK)
                if not block:
                    break
                count += len(block)
                if count > max_bytes or count > before.st_size:
                    raise ValueError('Source grew during snapshot')
                digest.update(block)
                snapshot.write(block)
            after = os.fstat(src.fileno())
            signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
            if count != before.st_size or signature(before) != signature(after):
                raise ValueError('Source changed during snapshot')
            snapshot.flush()
            snapshot.seek(0)
            if etag is not None:
                info = client.stat(path)
                if not info['type_known'] or info['directory'] or info['etag'] != etag:
                    raise ValueError('Destination is not a verified file with the expected ETag')
            headers = {'Authorization': client.authorization,
                       'Content-Type': 'application/octet-stream',
                       'Content-Length': str(count),
                       **({'If-Match': etag} if etag is not None else {'If-None-Match': '*'})}
            req = urllib.request.Request(client.url(path), method='PUT', data=snapshot, headers=headers)
            with client.opener.open(req, timeout=30) as response:
                if response.status not in (200, 201, 204):
                    raise ValueError('Unexpected PUT response; inspect destination before retrying')
                # The server's acknowledgment is not a remote integrity verification.
                return {'bytes': count, 'sha256': digest.hexdigest(), 'http_status': response.status,
                        'remote_integrity_verified': False}
