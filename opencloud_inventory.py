"""Bounded, read-only file inventory and SHA-256 manifest tools."""
import argparse
import hashlib
import json
import os
import stat
import sys
import unicodedata

from opencloud_cli import LIMIT, segments, validate_etag
from opencloud_sync import MAX_ENTRIES, MAX_DEPTH, MAX_MANIFEST, validate

CHUNK = 256 * 1024
DEFAULT_TOTAL = 64 * 1024 * 1024
DEFAULT_ENTRIES = 2000
DEFAULT_DEPTH = 16


def limits(max_entries, max_depth, max_bytes=None):
    if not 1 <= max_entries <= MAX_ENTRIES or not 0 <= max_depth <= MAX_DEPTH:
        raise ValueError('Invalid inventory limits')
    if max_bytes is not None and max_bytes < 1:
        raise ValueError('Positive byte limit required')


def signature(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def manifest_bytes(result):
    encoded = json.dumps(validate(result), ensure_ascii=True, sort_keys=True, separators=(',', ':'))
    if len(encoded.encode('utf-8')) > MAX_MANIFEST:
        raise ValueError('Manifest exceeds supported serialization limit')
    return encoded


def local_manifest(root, *, max_entries=DEFAULT_ENTRIES, max_depth=DEFAULT_DEPTH,
                   max_bytes=DEFAULT_TOTAL):
    """Hash a POSIX directory, rejecting symlinks, special files and detected changes.

    This is not a filesystem snapshot. Quiesce writers for a reliable baseline.
    Limits fail the entire operation; no partial manifest is returned.
    """
    limits(max_entries, max_depth, max_bytes)
    if not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_DIRECTORY'):
        raise ValueError('Safe directory opening unavailable')
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    output = {}
    total = count = 0
    rootfd = os.open(root, directory_flags)
    root_device = os.fstat(rootfd).st_dev
    def walk(fd, prefix, depth):
        nonlocal total, count
        before = os.fstat(fd)
        with os.scandir(fd) as entries:
            for entry in entries:
                count += 1
                if count > max_entries:
                    raise ValueError('Inventory entry limit reached')
                name = prefix + entry.name
                parts = segments(name)
                if len(parts) > max_depth + 1 or len(name) > 4096:
                    raise ValueError('Inventory depth or path limit reached')
                # Reject undecodable filenames rather than generating ambiguous paths.
                name.encode('utf-8', errors='strict')
                meta = entry.stat(follow_symlinks=False)
                if meta.st_dev != root_device:
                    raise ValueError('Filesystem boundary encountered')
                if stat.S_ISDIR(meta.st_mode):
                    if depth >= max_depth:
                        raise ValueError('Inventory depth limit reached')
                    child = os.open(entry.name, directory_flags, dir_fd=fd)
                    try:
                        if signature(os.fstat(child)) != signature(meta):
                            raise ValueError('Directory changed during inventory')
                        walk(child, name+'/', depth+1)
                    finally:
                        os.close(child)
                elif stat.S_ISREG(meta.st_mode):
                    if total + meta.st_size > max_bytes:
                        raise ValueError('Inventory byte limit reached')
                    with os.fdopen(os.open(entry.name, file_flags, dir_fd=fd), 'rb') as stream:
                        if signature(os.fstat(stream.fileno())) != signature(meta):
                            raise ValueError('File changed during inventory')
                        digest = hashlib.sha256()
                        size = 0
                        while True:
                            block = stream.read(CHUNK)
                            if not block:
                                break
                            size += len(block)
                            total += len(block)
                            if size > meta.st_size or total > max_bytes:
                                raise ValueError('File size changed or byte limit reached')
                            digest.update(block)
                        if size != meta.st_size or signature(os.fstat(stream.fileno())) != signature(meta):
                            raise ValueError('File changed during inventory')
                        output[name] = digest.hexdigest()
                else:
                    raise ValueError('Symlink or special file encountered')
        if signature(os.fstat(fd)) != signature(before):
            raise ValueError('Directory changed during inventory')
    try:
        walk(rootfd, '', 0)
    finally:
        os.close(rootfd)
    manifest_bytes(output)
    return output


def remote_inventory(client, *, max_entries=DEFAULT_ENTRIES, max_depth=DEFAULT_DEPTH):
    """Walk the configured DAV root via depth-one metadata only; no GET or writes."""
    limits(max_entries, max_depth)
    queue = [('', 0)]
    result = {}
    while queue:
        directory, depth = queue.pop()
        rows = client.list(directory)
        parents = [r for r in rows if r['path'] == directory]
        if len(parents) != 1 or not parents[0]['type_known'] or not parents[0]['directory']:
            raise ValueError('Directory response is incomplete or ambiguous')
        for row in rows:
            path = row['path']
            if path == directory:
                continue
            parts = segments(path)
            parent = segments(directory)
            if parts[:-1] != parent or not row['type_known'] or path in result:
                raise ValueError('Invalid, duplicate or unknown inventory resource')
            if len(result) >= max_entries or len(path) > 4096:
                raise ValueError('Inventory entry or path limit reached')
            result[path] = row
            if row['directory']:
                if depth >= max_depth:
                    raise ValueError('Inventory depth limit reached')
                queue.append((path, depth+1))
    return [result[p] for p in sorted(result)]


def find_files(rows, query, *, extension=None):
    """Filter metadata locally, case-insensitively; never search file contents."""
    if not query or len(query) > 256:
        raise ValueError('A nonempty query of at most 256 characters is required')
    normalize = lambda value: unicodedata.normalize('NFC', value).casefold()
    term = normalize(query)
    suffix = normalize(extension.lstrip('.')) if extension else None
    if extension is not None and not suffix:
        raise ValueError('Extension cannot be empty')
    return [r for r in rows if not r['directory'] and term in normalize(r['path'])
            and (suffix is None or normalize(r['path']).endswith('.'+suffix))]


def remote_manifest(client, *, max_entries=DEFAULT_ENTRIES, max_depth=DEFAULT_DEPTH,
                    max_bytes=DEFAULT_TOTAL):
    """Read full file bytes using strong ETags and recheck the inventory.

    The buffered client caps each file at 8 MiB. Any missing ETag, size,
    incomplete response or detected change invalidates the entire manifest.
    This is not an atomic server snapshot; quiesce writers before use.
    """
    limits(max_entries, max_depth, max_bytes)
    options = dict(max_entries=max_entries, max_depth=max_depth)
    first = remote_inventory(client, **options)
    result = {}
    total = 0
    for row in first:
        if row['directory']:
            continue
        tag = row['etag']
        validate_etag(tag)
        size = row['size']
        if not isinstance(size, str) or not size.isascii() or not size.isdecimal() or len(size)>20:
            raise ValueError('Missing or invalid file size')
        size = int(size)
        if size > LIMIT or total + size > max_bytes:
            raise ValueError('Manifest byte limit reached')
        data, headers = client.request('GET', row['path'],
            headers={'If-Match':tag,'Accept-Encoding':'identity'})
        if (headers.get('ETag') != tag or len(data) != size or
                headers.get('Content-Range') is not None or
                headers.get('Content-Encoding','identity').strip().lower() != 'identity'):
            raise ValueError('File changed or returned incomplete data')
        total += len(data)
        result[row['path']] = hashlib.sha256(data).hexdigest()
    if remote_inventory(client, **options) != first:
        raise ValueError('Remote inventory changed during hashing')
    manifest_bytes(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', help='Explicitly authorized local directory')
    parser.add_argument('--max-entries', type=int, default=DEFAULT_ENTRIES)
    parser.add_argument('--max-depth', type=int, default=DEFAULT_DEPTH)
    parser.add_argument('--max-bytes', type=int, default=DEFAULT_TOTAL)
    args = parser.parse_args()
    try:
        result = local_manifest(args.root, max_entries=args.max_entries,
                                max_depth=args.max_depth,max_bytes=args.max_bytes)
        print(manifest_bytes(result))
    except (OSError, ValueError, RecursionError):
        print('Inventory failed; no complete manifest produced.',file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
