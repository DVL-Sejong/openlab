#!/usr/bin/env python3
"""Score the fixation events written by run_detector.py against the reference transition sequence.

    python3 baselines/evaluate_detectors.py visual_search
    python3 baselines/evaluate_detectors.py visual_search --detectors remodnav uneye

Each event takes the unit under its position. An observation is scored for a detector when its reference and the
sequence of the detector both hold at least two units.
"""
from __future__ import annotations
import argparse, csv, json, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import olgaze as og
from baselines import detectors as D


def sequence(path: Path, unit_map) -> list[int]:
    if not path.exists():
        return []
    with open(path, newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return []
    return og.collapse(og.assign_units([float(r['x']) for r in rows], [float(r['y']) for r in rows], unit_map))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('recording', choices=sorted(og.RECORDINGS))
    ap.add_argument('--detectors', nargs='+', choices=D.DETECTORS, default=list(D.DETECTORS))
    ap.add_argument('--root', default=str(HERE / 'output'))
    a = ap.parse_args()
    rec = og.RECORDINGS[a.recording]
    present = [d for d in a.detectors if (Path(a.root) / d / a.recording).is_dir()]
    scores = {d: [] for d in present}
    evaluated = 0
    for row in og.observations(a.recording):
        t, x, y = og.load_gaze(a.recording, row['observation'])
        if len(t) == 0:
            continue
        unit_map = og.load_map(a.recording, row['stimulus'])
        reference = og.reference_sequence(x, y, unit_map, rec.radius_px)
        if len(set(reference)) < 2:
            continue
        evaluated += 1
        for d in present:
            seq = sequence(Path(a.root) / d / a.recording / f"{row['observation']}.csv", unit_map)
            if len(set(seq)) >= 2:
                scores[d].append(og.transition_scores(reference, seq)['nlcs'])
    print(f'{a.recording}: {evaluated} observations in the evaluation set')
    result = {d: dict(scored=len(v), excluded=evaluated - len(v), nlcs=statistics.median(v) if v else None) for d, v in scores.items()}
    for d, r in result.items():
        print(f"{d:10s} scored {r['scored']:6d}  excluded {r['excluded']:5d}  LCS {r['nlcs']:.3f}" if r['scored'] else f'{d:10s} no scored observation')
    exp = HERE.parent / 'expected' / 'detectors.json'
    if exp.exists():
        want = json.loads(exp.read_text()).get(a.recording, {})
        for d, r in result.items():
            if d in want:
                same = r['scored'] == want[d]['scored'] and r['nlcs'] is not None and abs(r['nlcs'] - want[d]['nlcs']) <= 1e-9
                print(f'expected/detectors.json, {d}:', 'reproduced' if same else 'DIFFERENT')


if __name__ == '__main__':
    main()
