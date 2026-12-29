"""Read-only pre7 progress. Ctrl-C only exits this monitor."""
import argparse
import sys
import time

from pre7_queue import active
from pre7_common import WORK,REPORT,FOLDER,TASKS
from parcel5_split_monitor import read,lines,progress


def display():
    running = active()
    log = lines(WORK/'queue.log')
    log = log[max((i for i,v in enumerate(log) if v.startswith('Starting pre7')),default=0):]
    done = bool(read(REPORT/'results.json')) and any(s.startswith('Finished pre7') for s in log)
    state = 'Complete' if done else 'Running' if running else 'Stopped' if log else 'Waiting'
    files = [p for p in (WORK/'queue.log',*FOLDER.glob('*/*.log'),*FOLDER.glob('*/calls.jsonl')) if p.exists()]
    elapsed = round(time.time()-max((p.stat().st_mtime for p in files),default=time.time()))
    lock = read(REPORT/'training-lock.json')
    info = [f"Phase pre7 · supervised · {time.strftime('%H:%M:%S')} · {state} · last update {elapsed}s ago",
            '',f"{'Task':<12}{'Features':>13}{'Fits':>7}{'Dev correct':>20}{'Decoder':>15}   Admission"]
    for task in TASKS:
        n = sum(lock.get('data',{}).get('counts',{}).get(task,{}).values())
        feature = read(REPORT/f'{task}-features.json')
        fit = read(REPORT/f'{task}-fit.json')
        decoder = read(REPORT/f'{task}-decoder.json')
        raw = next((s.split() for s in reversed(log) if s.startswith(f'Features {task} ')),None)
        count = feature.get('examples',raw[2] if raw else '0')
        number = 6 if fit else sum(s.startswith(f'Fitted {task} ') for s in log)
        status = 'Decoding' if fit else 'Fitting' if feature else 'Extracting' if raw else 'Queued'
        dev = live = '–'
        if fit:
            dev = f"{fit['base']['correct']}→{fit['trained']['correct']}/{fit['base']['examples']}"
        if decoder:
            live = f"{decoder['base']['correct']}→{decoder['trained']['correct']}/{len(decoder['ids'])}"
            status = 'Included' if decoder['eligible'] else 'Excluded'
        info.append(f"{task:<12}{str(count)+'/'+str(n):>13}{str(number)+'/6':>7}{dev:>20}{live:>15}   {status}")
    info += ['','Development and decoder counts show base → trained for each task.']
    panels = read(REPORT/'evaluation-lock.json').get('panels')
    if panels:
        info += ['',f"{'Panel':<14}{'Chats':>10}{'Turns':>11}{'109':>7}{'SFT':>7}{'Pre7':>7}   Status"]
        for name in panels:
            folder = FOLDER/f'{name}-extension'
            n,turns,_,flag = progress(folder,read(FOLDER/f'{name}.json'),False)
            records = read(REPORT/f'{name}.json').get('runs',{})
            scores = [str(records[m]['current'].get('passed',0)) if m in records else '–'
                      for m in ('previous','supervised','extension')]
            panel = 'recent 96' if name=='fresh' else name
            info.append(f'{panel:<14}{n:>10}{turns:>11}'+''.join(f'{x:>7}' for x in scores)+'   '+flag)
        info += ['Only chats that reached included tasks are run. Scores are completed chats.']
    elif panels is None:
        info.append('Targeted application tests follow admission. No application scores yet.')
    else:
        info.append('No task passed the admission gates. Baselines retained.')
    if done:
        info.append(str(REPORT/'results.md'))
    elif running and log:
        info += ['',log[-1][:155]]
        if elapsed>300:
            info.append('No recent progress. Inspect '+str(WORK/'queue.log'))
    elif log:
        info += ['Inspect '+str(WORK/'queue.log'),*log[-4:]]
    return '\n'.join(info),done or not running


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once',action='store_true')
    once = parser.parse_args().once
    try:
        while True:
            message,stop = display()
            if sys.stdout.isatty() and not once:
                print('\033[2J\033[H',end='')
            print(message,flush=True)
            if once or stop:
                break
            time.sleep(5)
    except KeyboardInterrupt:
        print()
