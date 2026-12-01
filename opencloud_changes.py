"""Offline manifest differences and incremental backup plans. Never writes data."""
import argparse
import collections
import json
import sys
from opencloud_sync import load, validate, ambiguous_paths

def changes(previous, current, *, include_paths=False):
    """Observed differences between two complete manifests, not an audit log."""
    previous,current=map(validate,(previous,current))
    paths=set(previous)|set(current)
    ambiguous=ambiguous_paths(paths)
    rows=[]
    for path in sorted(paths):
        old,new=previous.get(path),current.get(path)
        if path in ambiguous: state='path-conflict'
        elif old==new: continue
        elif old is None: state='added'
        elif new is None: state='removed'
        else: state='modified'
        rows.append({'path':path,'state':state})
    report={'basis':'manifest comparison; no actor or event-time attribution',
            'counts':dict(sorted(collections.Counter(row['state'] for row in rows).items())),
            'previous_files':len(previous),'current_files':len(current)}
    if include_paths:
        report['entries']=rows
    return report

def incremental_plan(previous,current,*,include_paths=False):
    """Review-only plan preserving prior backup generations."""
    previous,current=map(validate,(previous,current))
    diff=changes(previous,current,include_paths=True)
    previous_digests=set(previous.values())
    action_counts=collections.Counter()
    new_objects=set()
    entries=[]
    blocked=bool(diff['counts'].get('path-conflict'))
    for row in diff['entries']:
        path,state=row['path'],row['state']
        if state=='path-conflict':
            action='resolve-path-conflict'
        elif state=='removed':
            action='retain-prior-version'
        elif blocked:
            action='hold-until-conflicts-resolved'
        elif current[path] in previous_digests:
            action='verify-existing-backup-object'
        else:
            action='stage-new-content'
            new_objects.add(current[path])
        action_counts[action]+=1
        entries.append({'path':path,'action':action})
    result={'mode':'review-only','blocked_by_path_conflicts':blocked,
            'previous_files':len(previous),'current_files':len(current),
            'unchanged_files':sum(previous.get(p)==h for p,h in current.items()),
            'unique_new_content_objects':len(new_objects),
            'actions':dict(sorted(action_counts.items())),
            'retention':'retain prior generations; never delete backup content'}
    if include_paths:
        result['entries']=entries
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['activity','incremental-backup'])
    p.add_argument('previous'); p.add_argument('current')
    p.add_argument('--include-paths',action='store_true',help='Explicitly expose private relative file names')
    a=p.parse_args()
    try:
        function=changes if a.action=='activity' else incremental_plan
        report=function(load(a.previous),load(a.current),include_paths=a.include_paths)
        print(json.dumps(report,ensure_ascii=True,indent=2))
        return 1 if report.get('blocked_by_path_conflicts') or report.get('counts',{}).get('path-conflict') else 0
    except (ValueError,OSError,RecursionError):
        print('Invalid manifest input; no changes made.',file=sys.stderr)
        return 2

if __name__=='__main__':
    sys.exit(main())
