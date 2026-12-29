"""Single-writer, resumable, local pre7 supervised run."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from pre7_common import REPORT, WORK, TASKS, lab, ev, checked


def active():
    try:
        with (WORK/'queue.lock').open('r') as f:
            fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except FileNotFoundError:
        pass
    return False


def worker():
    os.chdir(lab.ROOT)
    with (WORK/'queue.lock').open('a') as writer:
        try:
            fcntl.flock(writer,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another pre7 worker is active')
            return
        (WORK/'queue.pid').write_text(str(os.getpid()))
        def run(*parts):
            print(time.ctime(),*parts,flush=True)
            subprocess.run(parts,check=True,pass_fds=(writer.fileno(),))
        try:
            print('Starting pre7',time.ctime(),flush=True)
            if sys.platform=='darwin':
                subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())])
            checked()
            offline = ['bash','scripts/parcel-sft.sh']
            for task in TASKS:
                for name,program in [('features',['scripts/pre7_features.py','extract']),
                                     ('fit',['scripts/pre7_fit.py']),
                                     ('decoder',['scripts/pre7_features.py','validate'])]:
                    if not (REPORT/f'{task}-{name}.json').exists():
                        run(*offline,*program,task)
            run('.venv/bin/python','-u','scripts/pre7_eval.py')
            print('Finished pre7',time.ctime(),flush=True)
        except BaseException:
            traceback.print_exc()
            print('FAILED pre7',time.ctime(),flush=True)
            raise SystemExit(1)


def start():
    if active():
        print('Already running')
        return
    WORK.mkdir(exist_ok=True,parents=True)
    with (WORK/'queue.log').open('a') as log:
        proc = subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'--worker'],
             cwd=lab.ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        print('Started pre7',proc.pid,'log',log.name)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',action='store_true')
    if parser.parse_args().worker:
        worker()
    else:
        start()
