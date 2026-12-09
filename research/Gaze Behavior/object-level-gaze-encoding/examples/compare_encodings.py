#!/usr/bin/env python3
"""Compare the sequences of the proposed encoder and of I-VT directly, without the reference.

    python3 examples/compare_encodings.py visual_search --workers 4
    python3 examples/compare_encodings.py mit1003 --workers 4
    python3 examples/compare_encodings.py visual_search --radius-deg 1.0

Per observation: identical sequences, same set of units, LCS over the length of the longer sequence,
transitions and revisits. Per stimulus, over its observers: the object of longest dwell time, the most
frequent transition and the overlap of the two distributions of transitions.
"""
from __future__ import annotations
import argparse, json, statistics, sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import olgaze as og

ENCODINGS = ('proposed', 'I-VT')


def encode_observation(task):
    recording, row, radius_px = task
    rec = og.RECORDINGS[recording]
    t, x, y = og.load_gaze(recording, row['observation'])
    if len(t) < 2:
        return None
    unit_map = og.load_map(recording, row['stimulus'])
    events = {
        'proposed': og.encode_object_level(t, x, y, unit_map, radius_px, rec.theta_px_per_ms),
        'I-VT': og.encode_coordinate_level(t, x, y, unit_map, rec.theta_px_per_ms, 'centroid'),
    }
    reference = og.reference_sequence(x, y, unit_map, rec.radius_px)
    return dict(stimulus=row['stimulus'], evaluated=len(set(reference)) >= 2,
                sequence={k: og.transition_sequence(v) for k, v in events.items()},
                dwell={k: og.dwell_times(v, rec.sample_interval_us) for k, v in events.items()})


def summarize(results: list[dict]) -> dict:
    ev = [r for r in results if r['evaluated']]
    pairs = [og.compare_sequences(r['sequence']['proposed'], r['sequence']['I-VT']) for r in ev]
    share = lambda flags: sum(flags) / len(flags) if flags else None
    out = dict(evaluation_set=len(ev), identical=share([p['identical'] for p in pairs]), same_set=share([p['same_set'] for p in pairs]),
               lcs_over_longer=statistics.median(p['lcs_over_longer'] for p in pairs if p['lcs_over_longer'] is not None), encodings={})
    for name in ENCODINGS:
        m = [og.sequence_measures(r['sequence'][name]) for r in ev if r['sequence'][name]]
        out['encodings'][name] = dict(observations=len(m), transitions=statistics.median(q['transitions'] for q in m),
                                      with_revisit=share([q['revisits'] > 0 for q in m]))
    by_stimulus: dict[str, list[dict]] = {}
    for r in results:
        by_stimulus.setdefault(r['stimulus'], []).append(r)
    dwell, top, overlap = [], [], []
    for _, obs in sorted(by_stimulus.items()):
        a, b = (og.longest_dwell(r['dwell'][name] for r in obs) for name in ENCODINGS)
        if a is not None and b is not None:
            dwell.append(a == b)
        ca, cb = (og.transition_counts(r['sequence'][name] for r in obs) for name in ENCODINGS)
        if ca and cb:
            top.append(bool(og.most_frequent_transitions(ca) & og.most_frequent_transitions(cb)))
            overlap.append(og.distribution_overlap(ca, cb))
    out['stimuli'] = dict(with_dwell=len(dwell), same_longest_dwell=share(dwell), with_transition=len(top),
                          same_most_frequent_transition=share(top), overlap=statistics.fmean(overlap) if overlap else None)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('recording', choices=sorted(og.RECORDINGS))
    ap.add_argument('--radius-deg', type=float, help='stabilization radius of the proposed encoder (default: the selected radius)')
    ap.add_argument('--workers', type=int, default=1)
    a = ap.parse_args()
    rec = og.RECORDINGS[a.recording]
    radius_deg = rec.radius_deg if a.radius_deg is None else a.radius_deg
    tasks = [(a.recording, row, radius_deg * rec.px_per_deg) for row in og.observations(a.recording)]
    if a.workers > 1:
        with Pool(a.workers) as pool:
            results = pool.map(encode_observation, tasks, chunksize=16)
    else:
        results = [encode_observation(t) for t in tasks]
    s = summarize([r for r in results if r])
    e, st = s['encodings'], s['stimuli']
    pct = lambda v: f'{100 * v:5.1f} %'
    print(f"{a.recording}: {s['evaluation_set']} observations in the evaluation set, proposed encoder at {radius_deg:g} deg")
    print(f"identical sequences            {pct(s['identical'])}")
    print(f"same set of units              {pct(s['same_set'])}")
    print(f"LCS over the longer sequence   {s['lcs_over_longer']:.3f} (median)")
    print(f"{'':30s} {'proposed':>9s} {'I-VT':>9s}")
    print(f"{'transitions (median)':30s} {e['proposed']['transitions']:9g} {e['I-VT']['transitions']:9g}")
    print(f"{'observations with a revisit':30s} {pct(e['proposed']['with_revisit']):>9s} {pct(e['I-VT']['with_revisit']):>9s}")
    print(f"same object of longest dwell time   {pct(st['same_longest_dwell'])} of {st['with_dwell']} stimuli")
    print(f"same most frequent transition       {pct(st['same_most_frequent_transition'])} of {st['with_transition']} stimuli")
    print(f"overlap of the transition distributions   {st['overlap']:.3f} (mean over the stimuli)")
    exp = Path(__file__).resolve().parent.parent / 'expected' / 'comparison.json'
    if exp.exists() and a.radius_deg is None:
        want = json.loads(exp.read_text()).get(a.recording)
        if want:
            same = lambda v, w: v == w if isinstance(w, int) else abs(v - w) <= 1e-9
            ok = all(same(s[k], want[k]) for k in ('evaluation_set', 'identical', 'same_set', 'lcs_over_longer'))
            ok &= all(same(e[n][k], v) for n in ENCODINGS for k, v in want['encodings'][n].items())
            ok &= all(same(st[k], v) for k, v in want['stimuli'].items())
            print('expected/comparison.json:', 'reproduced' if ok else 'DIFFERENT')


if __name__ == '__main__':
    main()
