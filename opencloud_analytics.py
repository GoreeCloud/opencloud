"""Metadata-only storage summaries; no content access, caching or external telemetry."""
import collections
import re

def storage_summary(rows):
    """Logical file sizes, not physical consumption or account quota."""
    files = directories = unknown = total = empty = 0
    sizes = collections.Counter()
    seen = set()
    for row in rows:
        path = row['path']
        if path in seen or not row['type_known']:
            raise ValueError('Duplicate or unknown resource')
        seen.add(path)
        if row['directory']:
            directories += 1
            continue
        files += 1
        raw = row.get('size')
        if not isinstance(raw,str) or not re.fullmatch(r'[0-9]{1,20}',raw):
            unknown += 1
            continue
        size = int(raw)
        total += size
        empty += size == 0
        bucket = ('under_1_MiB' if size < 1024**2 else
                  '1_to_under_10_MiB' if size < 10*1024**2 else
                  '10_to_under_100_MiB' if size < 100*1024**2 else
                  '100_MiB_and_above')
        sizes[bucket] += 1
    return {'files':files,'directories':directories,'known_logical_bytes':total,
            'unknown_size_files':unknown,'empty_files':empty,
            'complete_size_metadata':unknown==0,'size_buckets':dict(sorted(sizes.items())),
            'basis':'visible WebDAV metadata; not physical usage or quota'}
