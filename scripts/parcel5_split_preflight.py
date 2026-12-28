"""Exercise the pinned local switcher with two existing checkpoints, without using any test questions."""
from parcel5_split_model import verify, switcher, COVERAGE, sft
from parcel5_split_train import PREV_WORK

if __name__=='__main__':
    verify()
    model,_=sft.load(41)
    # A previously verified, distinct checkpoint stands in for the yet-untrained adapter.
    switcher(model,dict(coverage=COVERAGE,other=PREV_WORK/'joint/109'))
    print('Preflight passed. Each checkpoint loaded alone and stock weights restored in both directions.')
