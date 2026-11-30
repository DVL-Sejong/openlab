#!/usr/bin/env python3
"""Run one released detector on a recording and write its fixation events.

    python3 baselines/run_detector.py remodnav visual_search --workers 4
    python3 baselines/run_detector.py uneye visual_search
    python3 baselines/run_detector.py gazenet visual_search
    python3 baselines/run_detector.py cnn_blstm visual_search --model path/to/model.h5

One file per observation is written to baselines/output/<detector>/<recording>/.
"""
from __future__ import annotations
import argparse, csv, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import olgaze as og
from baselines import detectors as D


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('detector', choices=D.DETECTORS)
    ap.add_argument('recording', choices=sorted(og.RECORDINGS))
    ap.add_argument('--out', help='output folder')
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--limit', type=int, help='only the first observations')
    ap.add_argument('--model', help='model file of the 1D CNN-BLSTM')
    ap.add_argument('--python', help='interpreter of the environment of the detector')
    ap.add_argument('--exe', help='remodnav executable')
    a = ap.parse_args()
    rows = og.observations(a.recording)[:a.limit]
    data = {r['observation']: og.load_gaze(a.recording, r['observation']) for r in rows}
    data = {k: v for k, v in data.items() if len(v[0])}
    if a.detector == 'remodnav':
        events = D.remodnav(data, a.recording, a.workers, a.exe)
    elif a.detector == 'uneye':
        events = D.uneye(data, a.recording, a.python)
    elif a.detector == 'gazenet':
        events = D.gazenet(data, a.recording, a.python)
    else:
        if not a.model:
            ap.error('cnn_blstm needs --model')
        events = D.cnn_blstm(data, a.recording, a.model, a.workers, a.python)
    out = Path(a.out) if a.out else HERE / 'output' / a.detector / a.recording
    out.mkdir(parents=True, exist_ok=True)
    for name, ev in events.items():
        with open(out / f'{name}.csv', 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['t_start', 't_end', 'x', 'y', 'samples'])
            w.writerows((t0, t1, repr(x), repr(y), n) for t0, t1, x, y, n in ev)
    print(f'{a.detector}: {len(events)} of {len(data)} observations with a prediction -> {out}')


if __name__ == '__main__':
    main()
