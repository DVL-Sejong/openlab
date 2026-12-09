"""The four released detectors of the paper, each run as released on the gaze samples of a recording.

Every function takes ``data``, a dict that maps an observation to its timestamps (microseconds) and gaze coordinates
(stimulus pixels), and returns a dict that maps an observation to its fixation events ``(t_start, t_end, x, y, n)``.
An observation for which a detector gives no prediction is absent from the result.
"""
from __future__ import annotations
import json, math, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import olgaze as og                                                 # noqa: E402
from . import features                                              # noqa: E402

EXTERNAL = HERE / 'external'
ENVS = HERE / 'envs'
RATE_HZ = {'free_viewing': 33.373938300881235, 'visual_search': 239.98080153587713, 'mit1003': 240.0}
FRAME_PX = {'free_viewing': (1920.0, 1080.0), 'visual_search': (800.0, 600.0), 'mit1003': (1024.0, 768.0)}
VIEWING_MM = {'free_viewing': 650.0, 'visual_search': 750.0, 'mit1003': 609.6}
FRAME_DEG = {'visual_search': (23.5, 17.7)}
REMODNAV_SAVGOL_S = 0.019
UNEYE_MIN_SAMPLES = 25
UNEYE_WEIGHTS = 'weights_dataset3'
GAZENET_INPUT = 'olgaze_input'


def fixations_from_labels(t, x, y, is_fixation):
    """Maximal runs of fixation samples, with the mean position of each run."""
    out, i, n = [], 0, len(is_fixation)
    while i < n:
        if not is_fixation[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and is_fixation[j + 1]:
            j += 1
        out.append((int(t[i]), int(t[j]), float(np.mean(x[i:j + 1])), float(np.mean(y[i:j + 1])), j - i + 1))
        i = j + 1
    return out


def python_of(name: str) -> str:
    p = ENVS / name / 'bin' / 'python'
    return str(p) if p.exists() else sys.executable


# ---------------------------------------------------------------------------------------------- REMoDNaV
def savgol_length(rate_hz: float) -> float:
    """The filter length closest to the default that covers an odd number of samples greater than two."""
    return min((abs(k / rate_hz - REMODNAV_SAVGOL_S), k / rate_hz) for k in range(3, 41, 2))[1]


def remodnav(data: dict, recording: str, workers: int = 1, exe: str | None = None) -> dict:
    rec, rate = og.RECORDINGS[recording], RATE_HZ[recording]
    exe = exe or str(ENVS / 'remodnav' / 'bin' / 'remodnav')

    def one(item):
        name, (t, x, y) = item
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / 'in.tsv', Path(tmp) / 'out.tsv'
            np.savetxt(src, np.column_stack([x, y]), delimiter='\t', fmt='%.10f')
            r = subprocess.run([exe, str(src), str(dst), repr(1.0 / rec.px_per_deg), repr(rate), '--savgol-length', repr(savgol_length(rate))],
                               capture_output=True, text=True, cwd=tmp)
            if r.returncode != 0 or not dst.exists():
                return name, None
            lines = dst.read_text().strip().split('\n')
        head = lines[0].split('\t')
        events = []
        for row in (dict(zip(head, l.split('\t'))) for l in lines[1:]):
            if row['label'] != 'FIXA':
                continue
            a = max(int(round(float(row['onset']) * rate)), 0)
            b = min(int(round((float(row['onset']) + float(row['duration'])) * rate)), len(t) - 1)
            if b >= a:
                events.append((int(t[a]), int(t[b]), float(x[a:b + 1].mean()), float(y[a:b + 1].mean()), b - a + 1))
        return name, events

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return {k: v for k, v in pool.map(one, data.items()) if v is not None}


# ---------------------------------------------------------------------------------------------- U'n'Eye
def uneye(data: dict, recording: str, python: str | None = None) -> dict:
    rec = og.RECORDINGS[recording]
    todo = {k: v for k, v in data.items() if len(v[0]) >= UNEYE_MIN_SAMPLES}
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / 'in.json', Path(tmp) / 'out.json'
        src.write_text(json.dumps({k: [(x / rec.px_per_deg).tolist(), (y / rec.px_per_deg).tolist()] for k, (t, x, y) in todo.items()}))
        r = subprocess.run([python or python_of('uneye'), str(HERE / 'uneye_worker.py'), str(EXTERNAL / 'uneye'), str(src),
                            str(EXTERNAL / 'uneye' / 'training' / UNEYE_WEIGHTS), repr(RATE_HZ[recording]), str(dst)], capture_output=True, text=True, cwd=tmp)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-800:])
        pred = json.loads(dst.read_text())
    return {k: fixations_from_labels(*todo[k], np.asarray(p) == 0) for k, p in pred.items()}


# ---------------------------------------------------------------------------------------------- gazeNet
def gazenet(data: dict, recording: str, python: str | None = None) -> dict:
    rec = og.RECORDINGS[recording]
    w, h = FRAME_PX[recording]
    dtype = np.dtype([('t', np.float64), ('x', np.float32), ('y', np.float32), ('status', bool), ('evt', np.uint8)])
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / GAZENET_INPUT).mkdir()
        for name, (t, x, y) in data.items():
            if len(t) < 2:
                continue
            a = np.zeros(len(t), dtype=dtype)
            a['t'] = (t - t[0]) / 1e6
            a['x'] = (x - w / 2.0) / rec.px_per_deg
            a['y'] = (y - h / 2.0) / rec.px_per_deg
            a['status'] = np.isfinite(x) & np.isfinite(y)
            a['evt'] = a['status'].astype(np.uint8)
            np.save(root / GAZENET_INPUT / f'{name}.npy', a)
        r = subprocess.run([python or python_of('gazenet'), str(HERE / 'gazenet_launch.py'), str(EXTERNAL / 'gazenet'), str(root), GAZENET_INPUT,
                            '--save_pred', '--num_workers', '0'], capture_output=True, text=True, env=dict(os.environ, MPLBACKEND='agg'))
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-800:])
        out = {}
        for name, (t, x, y) in data.items():
            p = root / f'{GAZENET_INPUT}_gazeNet' / f'{name}.npy'
            if p.exists():
                evt = np.load(p)['evt']
                n = min(len(evt), len(t))
                out[name] = fixations_from_labels(t[:n], x[:n], y[:n], evt[:n].astype(int) == 1)
    return out


# ---------------------------------------------------------------------------------------------- 1D CNN-BLSTM
def arff_metadata(recording: str) -> dict:
    """Screen metadata from which the model computes the pixels per degree of the recording."""
    w, h = FRAME_PX[recording]
    dist = VIEWING_MM[recording]
    wd, hd = FRAME_DEG.get(recording, (w / og.RECORDINGS[recording].px_per_deg, h / og.RECORDINGS[recording].px_per_deg))
    return dict(width_px=w, height_px=h, width_mm=2.0 * dist * math.tan(math.radians(wd / 2.0)),
                height_mm=2.0 * dist * math.tan(math.radians(hd / 2.0)), distance_mm=dist)


def read_arff_labels(path: Path) -> np.ndarray:
    names, rows, col = [], [], None
    for line in open(path):
        s = line.strip()
        if not s or s.startswith('%'):
            continue
        low = s.lower()
        if low.startswith('@attribute'):
            names.append(s.split()[1])
        elif low.startswith('@data'):
            col = names.index('EYE_MOVEMENT_TYPE')
        elif not low.startswith('@') and col is not None:
            rows.append(s.split(',')[col])
    return np.array(rows, dtype=object)


def cnn_blstm(data: dict, recording: str, model: str, workers: int = 1, python: str | None = None) -> dict:
    meta = arff_metadata(recording)
    repo = EXTERNAL / 'deep_em_classifier'
    env = dict(os.environ, PYTHONPATH=f'{EXTERNAL}{os.pathsep}{repo}')
    py = python or python_of('cnn_blstm')
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / 'in', Path(tmp) / 'out'
        src.mkdir(); dst.mkdir()
        for name, (t, x, y) in data.items():
            if len(t) < 2:
                continue
            feats = features.compute(t, x, y)
            with open(src / f'{name}.arff', 'w') as f:
                f.write(f'@RELATION {name}\n\n')
                for k in ('width_px', 'height_px', 'width_mm', 'height_mm', 'distance_mm'):
                    f.write(f'%@METADATA {k} {meta[k]:.10f}\n')
                f.write('\n@ATTRIBUTE time INTEGER\n@ATTRIBUTE x NUMERIC\n@ATTRIBUTE y NUMERIC\n@ATTRIBUTE confidence NUMERIC\n')
                for k in features.ORDER:
                    f.write(f'@ATTRIBUTE {k} NUMERIC\n')
                f.write('\n@DATA\n')
                cols = [feats[k] for k in features.ORDER]
                for i in range(len(t)):
                    f.write(f'{int(t[i])},{x[i]:.10f},{y[i]:.10f},1.0,' + ','.join(f'{c[i]:.10f}' for c in cols) + '\n')

        def call(a, b):
            return subprocess.run([py, 'blstm_model_run.py', '--feat', 'speed', 'direction', '--model', str(Path(model).resolve()), '--in', str(a), '--out', str(b)],
                                  cwd=str(repo), env=env, capture_output=True, text=True)

        r = call(src, dst)
        missing = [p.stem for p in src.glob('*.arff') if not (dst / p.name).exists()]
        if missing and len(missing) == len(list(src.glob('*.arff'))):
            raise RuntimeError(r.stderr[-800:])
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            list(pool.map(lambda name: call(src / f'{name}.arff', dst / f'{name}.arff'), missing))
        out = {}
        for name, (t, x, y) in data.items():
            p = dst / f'{name}.arff'
            if p.exists():
                lab = read_arff_labels(p)
                n = min(len(lab), len(t))
                out[name] = fixations_from_labels(t[:n], x[:n], y[:n], lab[:n] == 'FIX')
    return out


DETECTORS = ('remodnav', 'uneye', 'gazenet', 'cnn_blstm')
