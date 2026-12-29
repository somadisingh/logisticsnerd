"""Read-only Phase 6 progress, including live training and the queued comparison."""
import argparse
import os
import sys
import time

from parcel5_split_monitor import read, lines, progress
from parcel6_model import FOLDER, RUNS, WORK, REPORT


def training(log, groups):
    stages = {'Reference': 'waiting', 'DPO': 'queued', 'SimPO': 'queued'}
    for line in log:
        if line.startswith('Verified 109 tensors'):
            stages['Reference'] = 'preparing'
        elif line.startswith('Frozen 109 log probabilities '):
            stages['Reference'] = ' '.join(line.split()[4:])
        elif line.startswith('Full forward parity errors'):
            stages['Reference'] = f'{groups} / {groups} checked'
            stages['DPO'] = 'starting'
        elif line.startswith(('dpo ', 'simpo ')):
            arm, status = line.split(' ', 1)
            stages['DPO' if arm == 'dpo' else 'SimPO'] = status + 's'
    return stages


def display():
    log = lines(WORK/'queue.log')
    lock = read(REPORT/'training-lock.json')
    groups = len(lock.get('order', []))
    stages = training(lines(WORK/'training.log'), groups)
    info = [f"Phase 6 · frozen 109 · {time.strftime('%H:%M:%S')} · {groups} batches per method"]
    for key, status in stages.items():
        if read(WORK/key.lower()/'trace.json'):
            status = f'{groups} / {groups} saved'
        info.append(f'{key:<13}{status}')
    info += ['', f"{'Suite':<13}{'Model':<12}{'Cases':>9}{'Turns':>10}{'Passed':>9}   Status"]
    verified = 0
    for suite, mode in RUNS:
        folder = FOLDER/f'{suite}-{mode}'
        prompts = read(FOLDER/f'{suite}.json') if suite != 'browser' else []
        count, turns, passed, status = progress(folder, prompts, suite == 'browser')
        verified += status == 'Verified'
        if suite != 'browser':
            report = read(REPORT/f'{suite}.json').get('runs', {}).get(mode, {})
            passed = report.get('current', {}).get('passed')
        score = '-' if passed is None else str(passed)
        info.append(f'{suite:<13}{mode:<12}{count:>9}{turns:>10}{score:>9}   {status}')
    info += ['', f'{verified}/{len(RUNS)} verified. Cases count completed conversations.']
    last = log[-1] if log else ''
    done = last.startswith('Finished Phase 6') and bool(read(REPORT/'results.json'))
    failed = last.startswith('FAILED')
    pid = lines(WORK/'queue.pid')
    if done:
        info.append(str(REPORT/'results.md'))
    elif pid and not failed:
        try:
            os.kill(int(pid[0]), 0)
        except ProcessLookupError:
            failed = True
        except PermissionError:
            pass
    if failed:
        info.append(f'Queue stopped. Check {WORK / "queue.log"}')
    if last:
        info.append(last[:160])
    return '\n'.join(info), done or failed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true')
    once = parser.parse_args().once
    try:
        while True:
            output, finished = display()
            if sys.stdout.isatty() and not once:
                print('\033[2J\033[H', end='')
            print(output, flush=True)
            if once or finished:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        print()
