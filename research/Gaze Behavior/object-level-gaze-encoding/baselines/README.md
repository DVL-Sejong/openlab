# Released detectors

The paper compares the proposed encoder with five coordinate-level strategies. I-VT is `encode_coordinate_level` of `olgaze`. The other four are released detectors, and this folder runs them as they were run for the paper: with the published code and weights, without retraining.

| Detector | Repository | Commit | Model |
|---|---|---|---|
| REMoDNaV | [psychoinformatics-de/remodnav](https://github.com/psychoinformatics-de/remodnav) | 5e0dffeb (version 1.1.2) | none |
| U'n'Eye | [berenslab/uneye](https://github.com/berenslab/uneye) | f97ca885 | `training/weights_dataset3` of the repository |
| gazeNet | [r-zemblys/gazeNet](https://github.com/r-zemblys/gazeNet) | 22749999 | `logdir/model_final/models/gazeNET_0004_00003750.pth.tar` of the repository |
| 1D CNN-BLSTM | [MikhailStartsev/deep_em_classifier](https://github.com/MikhailStartsev/deep_em_classifier) with [sp_tool](https://github.com/MikhailStartsev/sp_tool) at 1a388444 | 9a345a37 | three convolutional, one dense and one BLSTM layer, trained without the `bridge_1` video |

## Setup

```
sh baselines/setup.sh
```

The script needs Git and Python 3.10. It clones the repositories at the commits above into `baselines/external/`, converts gazeNet and sp_tool, which are Python 2 code, with `lib2to3`, replaces two divisions in `model.py` of gazeNet by integer divisions, and creates one virtual environment per detector in `baselines/envs/` from the files in `baselines/requirements/`. These files list the package versions used for the paper.

The model of the 1D CNN-BLSTM is not part of its repository. Download it from the archive that the README of `deep_em_classifier` links to, from the folder `LOO_3xvC@(32, 16, 8)_1xD@(32,)_1xB@(16,)_speed_direction_WINDOW_257_overlap_192`, and pass the file for `bridge_1` with `--model`. The SHA-256 of the file used for the paper is `a3a4dc1e6978eee5fa3a9108f3774ace332eb23fce16cfb32e8f7afa9da9c40b`.

## Running

The gaze data are read as described in the main README.

```
python3 baselines/run_detector.py remodnav visual_search --workers 4
python3 baselines/run_detector.py uneye visual_search
python3 baselines/run_detector.py gazenet visual_search
python3 baselines/run_detector.py cnn_blstm visual_search --model path/to/model.h5
python3 baselines/evaluate_detectors.py visual_search
```

`mit1003` in place of `visual_search` runs the detectors on the MIT1003 recording.

`run_detector.py` writes the fixation events of every observation to `baselines/output/<detector>/<recording>/`. `evaluate_detectors.py` gives each event the unit under its position, scores the sequences against the reference sequence and compares the result with `expected/detectors.json`:

| Detector | Visual search, scored | LCS | MIT1003, scored | LCS |
|---|---:|---:|---:|---:|
| REMoDNaV | 11,472 | 0.214 | 11,201 | 0.294 |
| U'n'Eye | 12,139 | 0.300 | 12,048 | 0.400 |
| gazeNet | 11,808 | 0.222 | 11,406 | 0.308 |
| 1D CNN-BLSTM | 11,827 | 0.225 | 11,310 | 0.308 |

`--limit 100` runs the first 100 observations. `--python` and `--exe` name an interpreter or the `remodnav` executable when the environments are somewhere else.

## Settings

| | Visual search | MIT1003 | Free viewing at 30 Hz |
|---|---|---|---|
| Sampling rate given to REMoDNaV and U'n'Eye | 239.98 Hz | 240 Hz | 33.37 Hz |
| Savitzky–Golay length of REMoDNaV | 0.0208 s | 0.0208 s | 0.0899 s |
| Pixels per degree | 34.04 | 36.14 | 61.5 |
| Frame | 800 × 600 | 1024 × 768 | 1920 × 1080 |
| Viewing distance | 750 mm | 609.6 mm | 650 mm |

- **Sampling rate.** REMoDNaV and U'n'Eye receive the rate given by the median interval between samples, and 240 Hz for the MIT1003 recording, whose samples carry no timestamps. gazeNet derives the rate from the timestamps. The 1D CNN-BLSTM takes no rate.
- **Frame.** The center of the frame is the origin of the angles passed to gazeNet, and the frame and the viewing distance are the screen metadata of the 1D CNN-BLSTM. The MIT1003 stimuli differ in size, and their most frequent size is used as the frame.
- **REMoDNaV.** All parameters are the defaults of the library except the length of the Savitzky–Golay filter. The library accepts a length only when it covers an odd number of samples greater than two, which the default of 0.019 s does at neither rate, so the nearest admissible length is used. Coordinates are passed in pixels with the size of a pixel in degrees.
- **U'n'Eye.** Coordinates are passed in degrees. Observations of fewer than 25 samples get no prediction.
- **gazeNet.** Coordinates are passed in degrees from the center of the stimulus, as in the data preparation of the repository. The script of the repository keeps only samples with an event label, so the label is set on every valid sample.
- **1D CNN-BLSTM.** The model reads speed and direction features. `features.py` computes them as the MATLAB scripts of the repository do. The screen metadata written to each input file give the pixels per degree of the recording.
- **Fixation events.** For every detector, a maximal run of samples labeled as fixation is one event, and its position is the mean of its samples.
