"""Single-writer local research queue. Accepts no external programs or URLs."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT/'docs/parcel-phase6-recovery'
WORK = ROOT/'.local-planning/local-ai'/REPORT.name


def worker():
    os.chdir(ROOT)
    with (WORK/'queue.lock').open('a') as writer:
        try:
            fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another worker is running')
            return
        (WORK/'queue.pid').write_text(str(os.getpid()))
        try:
            print('Starting Phase 6 recovery', time.ctime(), flush=True)
            if sys.platform=='darwin':
                subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())])
            python = ['.venv/bin/python','-u']
            offline = ['bash','scripts/parcel-sft.sh']
            def run(*parts):
                print(time.ctime(), *parts, flush=True)
                subprocess.run(parts, check=True, pass_fds=(writer.fileno(),))
            run(*python,'scripts/p6r_common.py')
            if not (REPORT/'features.json').exists():
                run(*offline,'scripts/p6r_features.py','extract')
            if not (REPORT/'selection.json').exists():
                run(*offline,'scripts/p6r_fit.py')
            if not (REPORT/'decoder.json').exists():
                run(*offline,'scripts/p6r_features.py','validate')
            run(*python,'-c','import sys; sys.path.insert(0,"scripts"); from p6r_score import learning; learning()')
            if not (REPORT/'evaluation-lock.json').exists():
                run(*python,'scripts/p6r_eval.py','freeze')
            run(*python,'scripts/p6r_eval.py','run')
            print('Finished Phase 6 recovery', time.ctime(), flush=True)
        except BaseException:
            traceback.print_exc()
            print('FAILED',time.ctime(),flush=True)
            raise SystemExit(1)


def start():
    WORK.mkdir(exist_ok=True,parents=True)
    with (WORK/'queue.log').open('a') as log:
        proc = subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'--worker'],
             cwd=ROOT, stdin=subprocess.DEVNULL,stdout=log, stderr=subprocess.STDOUT,start_new_session=True)
        print('Started worker',proc.pid,'· log',log.name)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true')
    if parser.parse_args().worker:
        worker()
    else:
        start()
