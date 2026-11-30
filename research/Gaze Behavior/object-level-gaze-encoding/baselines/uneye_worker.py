"""Runs in the environment of U'n'Eye: per-sample predictions for the observations of one input file.

    python uneye_worker.py <uneye repository> <input json> <weights> <sampling rate> <output json>
"""
import json, sys

import numpy as np

sys.path.insert(0, sys.argv[1])
import torch
import uneye

data = json.load(open(sys.argv[2]))
out = {}
for name, (x, y) in data.items():
    torch.manual_seed(0)
    np.random.seed(0)
    model = uneye.DNN(sampfreq=float(sys.argv[4]), weights_name=sys.argv[3])
    pred, _ = model.predict(np.asarray(x, dtype=float), np.asarray(y, dtype=float))
    out[name] = np.asarray(pred).ravel().astype(int).tolist()
json.dump(out, open(sys.argv[5], 'w'))
