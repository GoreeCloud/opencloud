"""Explicit, checksum-verified resumable downloads on a trusted POSIX filesystem."""
import hashlib
import hmac
import os
from pathlib import Path
import re
import stat
import urllib.request

from opencloud_cli import segments, validate_etag
from opencloud_transfer import CHUNK, DEFAULT_MAX_BYTES

RANGE_BYTES = 4 * 1024 * 1024

def resumable_download(client, path, destination, *, etag, expected_sha256,
                       max_bytes=DEFAULT_MAX_BYTES, resume=False):
    """Download bounded ranges, preserving completed ranges after failure.

    The caller supplies a trusted digest and strong ETag on every invocation.
    Partial files are private but not encrypted. Requires a trusted destination
    directory, POSIX locks, and same-filesystem hard links. No remote writes.
    """
    import fcntl
    if not segments(path) or type(max_bytes) is not int or max_bytes < 1:
        raise ValueError('A file path and positive byte limit are required')
    validate_etag(etag)
    if not isinstance(expected_sha256,str) or not re.fullmatch(r'[0-9a-fA-F]{64}',expected_sha256):
        raise ValueError('Independent SHA-256 digest required')
    if not hasattr(os,'O_NOFOLLOW') or not hasattr(os,'O_NONBLOCK'):
        raise ValueError('Safe partial file opening unavailable')
    dest = Path(destination)
    partial = dest.with_name(dest.name + '.opencloud-part')
    if os.path.lexists(dest):
        raise FileExistsError('Destination exists')
    meta = client.stat(path)
    if not meta['type_known'] or meta['directory'] or meta['etag'] != etag:
        raise ValueError('Remote version or resource type does not match')
    size = meta['size']
    if not isinstance(size,str) or not re.fullmatch(r'[0-9]{1,20}',size):
        raise ValueError('Missing or invalid remote file size')
    size = int(size)
    if size > max_bytes:
        raise ValueError('File exceeds configured byte limit')
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    if not resume:
        flags |= os.O_CREAT | os.O_EXCL
    fd = os.open(partial,flags,0o600)
    with os.fdopen(fd,'r+b',buffering=0) as out:
        fcntl.flock(out.fileno(),fcntl.LOCK_EX | fcntl.LOCK_NB)
        st = os.fstat(out.fileno())
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid() or
                st.st_mode & 0o077 or st.st_nlink != 1 or st.st_size > size):
            raise ValueError('Partial must be a private regular file of expected size')
        offset = st.st_size
        initial = offset
        # An interrupted write is rolled back on ordinary exceptions. A crash
        # may leave a shorter final range; the independent full digest still
        # prevents publication of corrupted or unrelated bytes.
        digest = hashlib.sha256()
        while True:
            block = out.read(CHUNK)
            if not block:
                break
            digest.update(block)
        while offset < size:
            end = min(size-1,offset+RANGE_BYTES-1)
            count = end-offset+1
            req = urllib.request.Request(client.url(path),method='GET',headers={
                'Authorization':client.authorization,'Accept-Encoding':'identity',
                'If-Match':etag,'Range':f'bytes={offset}-{end}'})
            with client.opener.open(req,timeout=30) as response:
                if (response.status != 206 or response.headers.get('ETag') != etag or
                    response.headers.get('Content-Range') != f'bytes {offset}-{end}/{size}' or
                    response.headers.get('Content-Encoding','identity').strip().lower() != 'identity' or
                    response.headers.get('Content-Length') != str(count)):
                    raise ValueError('Range response does not match requested version and offsets')
                data = response.read(count+1)
                if len(data) != count:
                    raise ValueError('Incomplete or oversized range')
            try:
                written = out.write(data)
                if written != count:
                    raise OSError('Incomplete local write')
                os.fsync(out.fileno())
            except BaseException:
                out.truncate(offset)
                os.fsync(out.fileno())
                raise
            digest.update(data)
            offset += count
        actual = digest.hexdigest()
        if not hmac.compare_digest(actual,expected_sha256.lower()):
            raise ValueError('Full SHA-256 mismatch; partial retained for explicit review')
        # Recheck the file and server before publication. Caller must keep the
        # destination directory private; same-user hostile changes are out of scope.
        final = client.stat(path)
        if not final['type_known'] or final['directory'] or final['etag'] != etag or final['size'] != str(size):
            raise ValueError('Remote version changed before publication')
        current = os.stat(partial,follow_symlinks=False)
        locked = os.fstat(out.fileno())
        if (current.st_dev,current.st_ino,current.st_size) != (locked.st_dev,locked.st_ino,size):
            raise ValueError('Partial file changed before publication')
        os.link(partial,dest,follow_symlinks=False)
        os.unlink(partial)
        return {'bytes':size,'sha256':actual,'resumed_bytes':initial}
