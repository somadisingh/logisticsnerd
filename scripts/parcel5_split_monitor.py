"""Read-only terminal progress for the separate Phase 5 conversation adapter."""
import argparse
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/parcel-sft16-split'
WORK = ROOT / '.local-planning/local-ai' / REPORT.name
EVAL = WORK / 'evaluation'


def read(path):
    try:
        return json.loads(path.read_bytes())
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError):
        return {}  # A report may be mid-write.


def lines(path):
    try:
        return path.read_text(errors='replace').splitlines()
    except FileNotFoundError:
        return []


def training():
    lock = read(REPORT / 'training-lock.json')
    groups = len(lock.get('groups', [])) or '?'
    logs = lines(WORK / 'training.log')
    steps = [s for s in logs if s.startswith('Step ')]
    state = steps[-1] if steps else f"0/{groups}   {'Preparing' if logs else 'Queued'}"
    if read(REPORT / 'checkpoint.json'):
        state = f'{groups}/{groups}   Verified'
    direct = read(REPORT / 'direct.json')
    total = len(read(REPORT / 'contrast.json')) or '?'
    pairs = [s for s in lines(WORK / 'contrast.log') if re.match(r'^Direct \d+/\d+', s)]
    progress = pairs[-1].split()[1] if pairs else f'0/{total}'
    if direct:
        progress = (f"{total}/{total}   Passed  Frozen 3.3 {direct['stock']['passed']}"
                    f"   Split {direct['split']['passed']}")
    return [f"Phase 5   Seed {lock.get('seed', '?')}   {time.strftime('%H:%M:%S')}",
            f'Training   {state}', f'Direct     {progress}']


def progress(folder, prompts, browser):
    verified = bool(read(folder / 'verified.json'))
    status = 'Verified' if verified else ('In progress' if folder.exists() else 'Queued')
    log = folder / 'run.log'
    passed = None
    if browser:
        count, turns = '-', '-'
        for line in lines(log):
            if line.startswith('{"checked"'):
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                count = f"{row['checked']}/{row['checked']}"
                passed = row['passed']
    elif prompts:
        expected = {p['id']: len(p['turns']) for p in prompts}
        seen = set()
        if verified:
            seen.update(expected)
        else:
            for line in lines(log):
                if not line.startswith('{"id"'):
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if expected.get(row['id']) == len(row['replies']):
                    seen.add(row['id'])
        count = f'{len(seen)}/{len(expected)}'
        turns = f'{sum(expected[k] for k in seen)}/{sum(expected.values())}'
        if not verified and len(seen) == len(expected):
            status = 'Verifying'
    else:
        count, turns = '-', '-'
    if status == 'In progress':
        latest = max(p.stat().st_mtime for p in (folder, log, folder / 'model.log') if p.exists())
        age = time.time() - latest
        if age > 180:
            status = f'Idle {int(age // 60)}m'
    return count, turns, passed, status


def display():
    output = training()
    runs = read(REPORT / 'evaluation-lock.json').get('runs', [])
    results = read(REPORT / 'results.json')
    fresh = results.get('fresh') or read(REPORT / 'fresh.json')
    labels = {'stock': 'Frozen 3.3', 'coverage': 'Coverage', 'split': 'Split'}
    verified = 0
    if runs:
        output.extend(['', f"{'Suite':<13}{'Model':<12}{'Cases':>9}{'Turns':>10}{'Passed':>9}   Status"])
    else:
        output.append('Waiting for evaluation schedule.')
    for suite, mode in runs:
        folder = EVAL / f'{suite}-{mode}'
        prompts = read(EVAL / f'{suite}.json') if suite != 'browser' else []
        cases, turns, passed, status = progress(folder, prompts, suite == 'browser')
        verified += status == 'Verified'
        report = fresh.get(mode, {}) if suite == 'fresh' else results.get(suite, {})
        score = report.get('current', report).get('passed', passed)
        shown = '-' if score is None else str(score)
        output.append(f'{suite.title():<13}{labels.get(mode, mode):<12}{cases:>9}{turns:>10}{shown:>9}   {status}')
    complete = bool(runs and results) and verified == len(runs)
    if runs:
        output.extend(['', f'{verified}/{len(runs)} evaluations verified. ' +
                       ('All scores saved.' if complete else 'Cases show completed scenarios.')])
    tail = [s for s in lines(WORK / 'queue.log') if s.strip()]
    failed = bool(tail and tail[-1].startswith('FAILED'))
    if failed:
        output.append(tail[-1])
        output.append(f"See {WORK / 'queue.log'}")
    return '\n'.join(output), complete or failed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true', help='Print one snapshot and exit')
    once = parser.parse_args().once
    try:
        while True:
            text, done = display()
            if sys.stdout.isatty() and not once:
                print('\033[2J\033[H', end='')
            print(text, flush=True)
            if once or done:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        print()
