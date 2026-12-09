from __future__ import annotations
import csv, io, zipfile
from pathlib import Path

import numpy as np

SAMPLE_INTERVAL_US = 1_000_000.0 / 240.0
OBSERVERS = ('CNG', 'ajs', 'emb', 'ems', 'ff', 'hp', 'jcw', 'jw', 'kae', 'krl', 'po', 'tmj', 'tu', 'ya', 'zb')


def _sources(folder: Path):
    for sub in ('DATA', '.'):
        if (folder / sub / OBSERVERS[0]).is_dir():
            return [(o, p.stem, p) for o in OBSERVERS for p in sorted((folder / sub / o).glob('*.mat'))]
    archive = folder / 'DATA.zip'
    if archive.is_file():
        z = zipfile.ZipFile(archive)
        out = []
        for name in sorted(z.namelist()):
            parts = name.split('/')
            if len(parts) == 3 and parts[0] == 'DATA' and parts[1] in OBSERVERS and parts[2].endswith('.mat'):
                out.append((parts[1], parts[2][:-4], name))
        return [(o, s, io.BytesIO(z.read(n))) for o, s, n in out]
    return []


def prepare(folder: Path, map_folder: Path) -> int:
    """Convert the eye data of MIT1003 (Judd et al., 2009) found in folder into gaze/<observation>.csv
    and observations.csv. The samples carry no timestamps and are placed on a 240 Hz grid. A sample
    with a negative coordinate is a blink and is dropped, like a sample outside the stimulus.
    Returns the number of observations written."""
    from scipy.io import loadmat
    sources = _sources(folder)
    if not sources:
        raise FileNotFoundError(
            f'No eye data found. Download DATA.zip from http://people.csail.mit.edu/tjudd/WherePeopleLook '
            f'and place it (or the unzipped DATA folder) in {folder}')
    (folder / 'gaze').mkdir(parents=True, exist_ok=True)
    rows = []
    for observer, stimulus, src in sources:
        if not (map_folder / f'{stimulus}.npz').is_file():
            continue
        with np.load(map_folder / f'{stimulus}.npz') as z:
            height, width = z['units'].shape
        m = loadmat(src, squeeze_me=True, struct_as_record=False)
        data = m[next(k for k in m if not k.startswith('__'))].DATA
        if isinstance(data, np.ndarray):
            data = data.flat[0]
        eye = np.atleast_2d(np.asarray(data.eyeData, dtype=np.float64))
        observation = f'{stimulus}_{observer}'
        n = 0
        with open(folder / 'gaze' / f'{observation}.csv', 'w', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['t_us', 'x', 'y'])
            for i, row in enumerate(eye):
                if not np.isfinite(row).all():
                    continue
                x, y = float(row[0]), float(row[1])
                if x < 0 or y < 0 or int(x) >= width or int(y) >= height:
                    continue
                w.writerow([int(round(1_000_000 + (i + 1) * SAMPLE_INTERVAL_US)), repr(x), repr(y)])
                n += 1
        rows.append(dict(observation=observation, stimulus=stimulus, observer=observer, samples=n))
    rows.sort(key=lambda r: r['observation'])
    with open(folder / 'observations.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    return len(rows)
