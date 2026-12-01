"""Offline backup-manifest verification and recovery planning (never restores)."""
import argparse
import json
import sys
from opencloud_sync import load, validate, ambiguous_paths

def verify_backup(expected, actual):
    """Compare independently acquired complete manifests. No network or file changes."""
    expected, actual = map(validate,(expected,actual))
    paths = set(expected)|set(actual)
    ambiguous = ambiguous_paths(paths)
    rows=[]
    for path in sorted(paths):
        if path in ambiguous:
            state='path-conflict'
        elif path not in actual:
            state='missing'
        elif path not in expected:
            state='unexpected'
        elif expected[path]!=actual[path]:
            state='digest-mismatch'
        else:
            continue
        rows.append({'path':path,'state':state})
    return {'matches_manifest':not rows,'expected_files':len(expected),
            'actual_files':len(actual),'issues':rows,'mode':'review-only'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('expected'); p.add_argument('actual')
    args=p.parse_args()
    try:
        result=verify_backup(load(args.expected),load(args.actual))
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return 0 if result['matches_manifest'] else 1
    except (OSError,ValueError,RecursionError):
        print('Backup comparison failed; no changes made.',file=sys.stderr)
        return 2

if __name__=='__main__':
    sys.exit(main())
