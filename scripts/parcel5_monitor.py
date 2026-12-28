"""Read-only progress display for the Phase 5 context comparison."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/parcel-sft16-context'
WORK = ROOT / '.local-planning/local-ai' / REPORT.name
EVAL = WORK / 'evaluation'


def read(path):
    try:
        return json.loads(path.read_bytes())
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return {}  # A log or result file can be mid-write.


def progress(folder, expected):
    if read(folder / 'verified.json'):
        return len(expected), sum(expected.values()), 'Verified'
    if not folder.exists():
        return 0, 0, 'Queued'
    seen = set()
    log = folder / 'run.log'
    if log.exists():
        with log.open('rb') as lines:
            for line in lines:
                if not line.startswith(b'{"id"') or not line.endswith(b'\n'):
                    continue
                row = json.loads(line)
                key = row['id']
                if len(row['replies']) == expected.get(key):
                    seen.add(key)
    latest = max(p.stat().st_mtime for p in (folder, log, folder / 'model.log') if p.exists())
    age = max(0, int(time.time() - latest))
    state = 'Verifying' if len(seen) == len(expected) else 'In progress'
    if age > 180:
        state = f'Idle {age // 60}m'
    return len(seen), sum(expected[k] for k in seen), state


def display():
    runs = read(REPORT / 'evaluation-lock.json')['runs']
    questions = {s: {c['id']: len(c['turns']) for c in read(EVAL / (s + '.json'))}
                 for s in {suite for suite, _ in runs}}
    reports = {s: read(REPORT / name).get('runs', {}) for s, name in
               [('fresh', 'fresh.json'), ('regression', 'joint-regression.json')]}
    old = read(REPORT / 'regression.json')
    grid = read(REPORT / 'grid.json')
    lines = [f"Phase 5   {time.strftime('%H:%M:%S')}   Trained {len(grid)} new adapters",
             'Earlier regression passes   3.3 = ' + str(old['reference']['passed']) + '   ' +
             '   '.join(f"{m[4:]} = {r['current']['passed']}" for m, r in old['runs'].items()), '',
             f"{'Suite':<12}{'Model':<14}{'Cases':>9}{'Turns':>10}{'Passed':>9}   Status"]
    verified = 0
    for suite, mode in runs:
        expected = questions[suite]
        count, turns, status = progress(EVAL / f'{suite}-{mode}', expected)
        verified += status == 'Verified'
        label = mode.replace('stock', 'Frozen 3.3').replace('both', 'Previous ').replace('joint', 'New ')
        passed = reports[suite].get(mode, {}).get('current', {}).get('passed', '-')
        cases = f'{count}/{len(expected)}'
        turns = f'{turns}/{sum(expected.values())}'
        lines.append(f'{suite.title():<12}{label:<14}{cases:>9}{turns:>10}{passed:>9}   {status}')
    complete = verified == len(runs) and all(m in reports[s] for s, m in runs)
    lines.extend(['', f'{verified}/{len(runs)} evaluations verified. ' +
                  ('All scores saved.' if complete else 'Cases count completed scenarios, not passes.')])
    for name in ('evaluation.log', 'score.log'):
        path = WORK / name
        if path.exists():
            tail = path.read_text(errors='replace').splitlines()[-15:]
            if any('Traceback (most recent call last)' in s or 'Error:' in s for s in tail):
                lines.append(f'Check {name}  {tail[-1][:100]}')
    return '\n'.join(lines), complete


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true', help='Print one snapshot and exit')
    once = parser.parse_args().once
    try:
        while True:
            text, complete = display()
            if sys.stdout.isatty() and not once:
                print('\033[2J\033[H', end='')
            print(text, flush=True)
            if once or complete:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        print()
