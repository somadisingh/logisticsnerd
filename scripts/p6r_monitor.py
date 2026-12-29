"""Read-only Phase 6 recovery progress. Safe to close without affecting the run."""
import argparse
import fcntl
import sys
import time

from parcel5_split_monitor import read, lines, progress
from p6r_queue import WORK, REPORT
from p6r_model import RUNS, FOLDER


def active():
    try:
        with (WORK/'queue.lock').open('r') as f:
            fcntl.flock(f, fcntl.LOCK_SH|fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except FileNotFoundError:
        return False
    return False


def display():
    live = active()
    log = lines(WORK/'queue.log')
    start = max((i for i,r in enumerate(log) if r.startswith('Starting Phase 6 recovery')),default=0)
    log = log[start:]
    done = bool(read(REPORT/'results.json')) and any(s.startswith('Finished Phase 6 recovery') for s in log)
    status = 'Finished' if done else 'Running' if live else 'Stopped' if log else 'Waiting'
    files = [p for p in (WORK/'queue.log',*FOLDER.glob('*/*.log'),*FOLDER.glob('*/calls.jsonl')) if p.exists()]
    age = max(0,int(time.time()-max((p.stat().st_mtime for p in files),default=time.time())))
    out = [f"Phase 6 recovery · {time.strftime('%H:%M:%S')} · {status} · last activity {age}s ago"]
    fit = read(REPORT/'selection.json')
    features = next((s for s in reversed(log) if s.startswith('Extracted ')),'Waiting')
    if read(REPORT/'features.json'):
        features = 'Verified'
    n = 24 if fit else sum(' dev correct ' in s for s in log)
    decoder = read(REPORT/'decoder.json')
    out += [f"Features {features}   Fits {n}/24   Decoder {'Verified' if decoder else 'Pending'}"]
    if fit:
        out += [f"109 dev {fit['previous']['correct']}/135"]
        for m in ('supervised','preference'):
            w = fit[m]
            out += [f"{m:<11} {w['method']:<11} rate {w['rate']}  pass {w['epoch']:>2}  dev {w['ensemble']['correct']}/135"]
    out += ['',f"{'Suite':<12}{'Model':<12}{'Cases':>10}{'Turns':>10}{'Passed':>9}   Status"]
    verified = 0
    suites = {}
    for suite,mode in RUNS:
        folder = FOLDER/f'{suite}-{mode}'
        prompts = read(FOLDER/f'{suite}.json') if suite!='browser' else []
        count,turns,passed,state = progress(folder,prompts,suite=='browser')
        verified += state=='Verified'
        if suite!='browser':
            if suite not in suites:
                suites[suite] = {m:r['current'].get('passed',0) for m,r in
                                 read(REPORT/f'{suite}.json').get('runs',{}).items()}
            passed = suites[suite].get(mode)
        if state.startswith('Idle') and live and age<180:
            state = 'In progress'
        show = '-' if passed is None else str(passed)
        out.append(f'{suite:<12}{mode:<12}{count:>10}{turns:>10}{show:>9}   {state}')
    out += ['', f'{verified}/{len(RUNS)} verified. Scores appear after all arms of a panel finish.']
    if done:
        out += [str(REPORT/'results.md')]
    elif not live and log:
        out += ['Queue is inactive. Inspect '+str(WORK/'queue.log'), *log[-4:]]
    elif log:
        if age>240:
            out += ['No new events in four minutes. Check the active model log before restarting.']
        out.append(log[-1][:145])
    return '\n'.join(out), done or not live


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--once',action='store_true')
    once = p.parse_args().once
    try:
        while True:
            output,stop = display()
            if sys.stdout.isatty() and not once:
                print('\033[2J\033[H',end='')
            print(output,flush=True)
            if once or stop:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        print()
