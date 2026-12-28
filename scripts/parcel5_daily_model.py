"""Run the unchanged split selector with a separate trace directory for the daily panel."""
from pathlib import Path
import sys

import parcel5_split_model as selector

FOLDER = selector.WORK.parent / 'parcel-sft16-daily' / 'evaluation'


if __name__ == '__main__':
    path, mode, port = sys.argv[1:]
    if Path(path) != FOLDER / ('fresh-' + mode):
        raise ValueError('Expected an isolated daily evaluation folder')
    selector.FOLDER = FOLDER
    selector.serve(Path(path), mode, int(port))
