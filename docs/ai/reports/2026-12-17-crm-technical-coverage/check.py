"""Recompute paired CRM widget measurements without sending chat requests."""
import csv
from collections import Counter
from pathlib import Path
from statistics import mean, median

with Path(__file__).with_name('turns.csv').open(encoding='utf-8', newline='') as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == 40
arms = [[r for r in rows if r['arm'] == arm] for arm in 'AB']
assert all([int(r['case']) for r in rs] == list(range(1, 21)) for rs in arms)
assert all((a['question'], a['target']) == (b['question'], b['target']) for a, b in zip(*arms))
assert sum(float(r['usd']) for r in rows) < .04
for arm, rs in zip('AB', arms):
    print(arm, 'usd', round(sum(float(r['usd']) for r in rs), 8))
    print('review hits', [r['case'] for r in rs if r['verified']])
    for group in ('all', 'target', 'new', 'control', 'without-first'):
        part = [r for r in rs if group == 'all' or group == 'target' and r['target']
                or group == 'new' and r['target'] and r['model'] != 'F86'
                or group == 'control' and not r['target'] or group == 'without-first' and r['case'] != '1']
        print(group, len(part), Counter(r['grade'] for r in part), 'fast', sum(r['mode'] == 'fast_path' for r in part))
        print('mean ms', {k: round(mean(float(r[k]) for r in part), 1)
                          for k in ('status', 'first', 'done', 'analysis', 'execution')})
        if group == 'all':
            a = sorted(int(r['done']) for r in part)
            print('p50, p90', median(a), a[17])
        if group == 'target':
            for name in ('technical', 'target in prompt', 'target cited'):
                def hit(r):
                    if name == 'technical':
                        return 'technical_docs' in r['domains'].split('|')
                    field = 'chunks' if name == 'target in prompt' else 'cited'
                    return bool(set(r['target'].split('|')) & set(r[field].split('|')))
                print(name, sum(hit(r) for r in part), 'misses', [r['case'] for r in part if not hit(r)])
for metric in ('first','done'):
    print('faster', metric, [a['case'] for a,b in zip(*arms) if int(b[metric]) < int(a[metric])])
