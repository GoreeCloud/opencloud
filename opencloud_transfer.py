"""Bounded, atomic WebDAV downloads. No third-party dependencies."""
import hashlib
import hmac
import os
from pathlib import Path
import re
import tempfile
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
