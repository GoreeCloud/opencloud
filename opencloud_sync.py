"""Offline, review-only three-way synchronization plans using SHA-256 manifests."""
import argparse
import collections
import json
import re
import sys
import unicodedata

from opencloud_cli import segments

MAX_MANIFEST = 8 * 1024 * 1024
MAX_ENTRIES = 20000
MAX_DEPTH = 64

def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result

def validate(manifest):
    if not isinstance(manifest, dict) or len(manifest) > MAX_ENTRIES:
        raise ValueError('Manifest must be a bounded path-to-SHA-256 object')
    result = {}
    for path, digest in manifest.items():
        parts = segments(path)
        if not parts or len(parts) > MAX_DEPTH or len(path) > 4096:
            raise ValueError('Invalid manifest path')
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', digest):
            raise ValueError('Every file needs a verified SHA-256 digest')
        result[path] = digest.lower()
    return result

def load(filename):
    with open(filename, 'rb') as f:
        data = f.read(MAX_MANIFEST + 1)
    if len(data) > MAX_MANIFEST:
        raise ValueError('Manifest exceeds limit')
    return validate(json.loads(data.decode('utf-8'), object_pairs_hook=strict_object))

def ambiguous_paths(paths):
    # Compare every prefix, not only full paths, for portable filesystem collisions.
    aliases = collections.defaultdict(set)
    prefix_files = set(paths)
    conflict_prefixes = set()
    for path in paths:
        parts = path.split('/')
        for i in range(1, len(parts)+1):
            prefix = '/'.join(parts[:i])
            canonical = unicodedata.normalize('NFC', prefix).casefold()
            aliases[canonical].add(prefix)
            if i < len(parts) and prefix in prefix_files:
                conflict_prefixes.add(prefix)
    conflict_prefixes.update(p for group in aliases.values() if len(group) > 1 for p in group)
    return {path for path in paths if any('/'.join(path.split('/')[:i]) in conflict_prefixes
                                         for i in range(1,len(path.split('/'))+1))}

def plan(base, local, remote):
    """All outputs are recommendations, never executable changes."""
    base, local, remote = map(validate, (base, local, remote))
    paths = set(base) | set(local) | set(remote)
    ambiguous = ambiguous_paths(paths)
    rows = []
    for path in sorted(paths):
        b, l, r = base.get(path), local.get(path), remote.get(path)
        if path in ambiguous:
            action = 'conflict-path'
        elif l == r:
            action = 'in-sync' if l is not None else 'both-absent'
        elif l is None or r is None:
            if b is None:
                action = 'review-download' if l is None else 'review-upload'
            elif (l or r) == b:
                action = 'review-deletion'
            else:
                action = 'conflict-delete-edit'
        elif l == b:
            action = 'review-download'
        elif r == b:
            action = 'review-upload'
        else:
            action = 'conflict-edit'
        rows.append({'path':path,'action':action,'base':b,'local':l,'remote':r})
    return {'mode':'review-only','counts':dict(sorted(collections.Counter(r['action'] for r in rows).items())),
            'entries':rows}

def duplicates(manifest):
    groups = collections.defaultdict(list)
    for path, digest in validate(manifest).items():
        groups[digest].append(path)
    return [{'sha256':digest,'paths':sorted(paths)} for digest, paths in sorted(groups.items()) if len(paths)>1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    s=sub.add_parser('plan'); s.add_argument('base'); s.add_argument('local'); s.add_argument('remote')
    d=sub.add_parser('duplicates'); d.add_argument('manifest')
    args=p.parse_args()
    try:
        result = plan(load(args.base),load(args.local),load(args.remote)) if args.action=='plan' else duplicates(load(args.manifest))
        print(json.dumps(result,ensure_ascii=True,indent=2))
    except (OSError,ValueError,RecursionError):
        print('Invalid or unreadable manifest; no changes made.',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':
    sys.exit(main())
