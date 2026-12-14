# Object-level gaze encoding

Code and data for the paper

> **Object Assignment for Gaze Samples and the Scale of Transitions Between Visited Objects in Images**<br>
> Sangbong Yoo<sup>1</sup> and Yun Jang<sup>2</sup> (corresponding author)<br>
> <sup>1</sup> Korea Institute of Science and Technology (KIST), Seoul, South Korea<br>
> <sup>2</sup> Sejong University, Seoul, South Korea

**Status:** the manuscript is under review.

A sequence of visited objects depends on how the gaze samples are turned into it. The proposed encoder assigns each gaze sample to an object of the object label map of the stimulus, merges label changes within a stated radius, and identifies fixation events within each run of one label, so a stabilization window of samples, and not a fixation event, receives an object. This repository contains the encoder, I-VT with object assignment under the same velocity rule, the reference sequence, the measures of the paper, the scripts that run the four released detectors of the comparison, and the object label maps of the visual-search and MIT1003 stimuli.

## Requirements

Python 3.9 or later with NumPy and SciPy. Matplotlib is needed only for `--plot`.

```
pip install -r requirements.txt
```

## Data

The gaze data are not distributed with this repository. Two of the three recordings of the paper are public.

| | Visual search | MIT1003 | Free viewing at 30 Hz |
|---|---|---|---|
| Name in the code | `visual_search` | `mit1003` | `free_viewing` |
| Task | Visual search | Free viewing | Free viewing |
| Sampling rate | 240 Hz | 240 Hz | 30 Hz |
| Stimuli | 912 | 1,003 | 89 |
| Observers | 14 | 15 | 9 |
| Observations | 12,768 | 15,045 | 801 |
| Evaluation set | 12,552 | 12,922 | 784 |
| Pixels per degree | 34.0 | 36.1 | 61.5 |
| Velocity threshold | 43.5°/s | 43.1°/s | 30°/s |
| Selected radius | 0.13° | 0.12° | 0.32° |

The evaluation set holds the observations whose reference sequence has two or more units.

**Visual search.** The recording is the eye data of Ehinger et al. (2009). Download "Dataset: EyeData" from <http://cvcl.mit.edu/SearchModels> and place `Dataset_EyeData.zip`, or the unzipped `Dataset_EyeData` folder, in `data/visual_search/`:

```
data/visual_search/Dataset_EyeData.zip
data/visual_search/maps/<stimulus>.npz
data/visual_search/maps/<stimulus>.json
```

**MIT1003.** The recording is the eye data of the MIT1003 dataset of Judd et al. (2009). Download `DATA.zip` from <http://people.csail.mit.edu/tjudd/WherePeopleLook> and place it, or the unzipped `DATA` folder, in `data/mit1003/`:

```
data/mit1003/DATA.zip
data/mit1003/maps/<stimulus>.npz
data/mit1003/maps/<stimulus>.json
```

The samples of this dataset carry no timestamps and are placed on a 240 Hz grid.

For both recordings, the first command that reads the recording converts the eye data into `data/<recording>/gaze/` and writes `data/<recording>/observations.csv`. Invalid samples and samples outside the stimulus are removed, and the remaining samples keep their place in time. Nothing else has to be prepared. For the stimuli, the observers, the apparatus and the procedure, please refer to the original papers:

> K. A. Ehinger, B. Hidalgo-Sotelo, A. Torralba, and A. Oliva. Modelling search for people in 900 scenes: A combined source model of eye guidance. *Visual Cognition*, 17(6–7):945–978, 2009.

> T. Judd, K. Ehinger, F. Durand, and A. Torralba. Learning to predict where humans look. In *2009 IEEE 12th International Conference on Computer Vision (ICCV)*, pages 2106–2113, 2009.

**Free viewing at 30 Hz.** The gaze data collected for this work are available from the corresponding author on reasonable request.

**Object label maps.** The maps of the 912 visual-search stimuli and of the 1,003 MIT1003 stimuli are included in `data/<recording>/maps/`. They were produced with the panoptic segmentation model EoMT (checkpoint `tue-mps/coco_panoptic_eomt_giant_1280`). Each `.npz` file holds the unit of every pixel, and the `.json` file gives the label, score and area of each unit. Unit 0 is the unlabeled region, the pixels that received no segment, and is kept as a unit. The stimulus images are not needed to run the code.

## Usage

```python
import olgaze as og

rec = og.RECORDINGS['visual_search']
t, x, y = og.load_gaze('visual_search', 'U0146_1LBE_13')
unit_map = og.load_map('visual_search', 'U0146_1LBE')

events = og.encode_object_level(t, x, y, unit_map, rec.radius_px, rec.theta_px_per_ms)
ivt = og.encode_coordinate_level(t, x, y, unit_map, rec.theta_px_per_ms)

a, b = og.transition_sequence(events), og.transition_sequence(ivt)
print(og.compare_sequences(a, b))

reference = og.reference_sequence(x, y, unit_map, rec.radius_px)
print(og.transition_scores(reference, a))
print(og.transition_scores(reference, b))
```

Inputs are timestamps in microseconds, gaze coordinates in stimulus pixels, and an integer array that gives the unit of every pixel, indexed `[row, column]`. The velocity threshold is in pixels per millisecond and the stabilization radius in pixels. Samples outside the stimulus have to be removed before encoding.

| Function | Result |
|---|---|
| `encode_object_level` | fixation events of the proposed encoder |
| `encode_coordinate_level(..., assignment='centroid')` | I-VT events with the unit under each centroid |
| `encode_coordinate_level(..., assignment='mode', radius_px=...)` | the same events with the most frequent stabilized label of their samples (I-VT, mode) |
| `transition_sequence` | units of the fixation events in temporal order, consecutive repetitions collapsed |
| `reference_sequence` | reference sequence, the units of the visits built from the samples |
| `compare_sequences` | two sequences compared directly: identical, same set of units, LCS over the length of the longer and of the shorter one |
| `transition_scores` | LCS and edit distance normalized by the reference length, and the precision |
| `sequence_measures` | distinct units, transitions and revisits of a sequence |
| `dwell_times`, `longest_dwell` | summed duration of the fixation events on each unit, and the unit of longest dwell time over the observers of a stimulus |
| `transition_counts`, `most_frequent_transitions`, `distribution_overlap` | transitions between two units counted over the observers of a stimulus, the most frequent ones, and the overlap of two such distributions |
| `path_geometry` | Jaccard similarity, DTW and discrete Fréchet distance against the recorded samples |

`min_samples` of the two encoding functions drops fixation events of fewer samples, which gives a minimum duration.

## Examples

One observation, with its fixation events, sequences and scores:

```
python3 examples/encode_observation.py visual_search U0146_1LBE_13
python3 examples/encode_observation.py visual_search U0146_1LBE_13 --plot observation.png
```

The proposed encoder and I-VT compared directly over a recording:

```
python3 examples/compare_encodings.py visual_search --workers 4
python3 examples/compare_encodings.py mit1003 --workers 4
```

The command prints the values below and compares them with `expected/comparison.json`. `--radius-deg 1.0` runs the proposed encoder at another stabilization radius.

| | Visual search | MIT1003 |
|---|---:|---:|
| Identical sequences | 13.7% | 28.9% |
| Same set of units | 30.0% | 55.6% |
| LCS over the longer sequence, median | 0.474 | 0.625 |
| Transitions, median, proposed encoder / I-VT | 8 / 3 | 8 / 4 |
| Observations with a revisit, proposed encoder / I-VT | 87.8% / 49.6% | 89.1% / 80.5% |
| Stimuli with the same object of longest dwell time | 93.8% | 97.1% |
| Stimuli with the same most frequent transition | 52.5% | 70.5% |

Every encoding scored against the reference sequence:

```
python3 examples/evaluate_recording.py visual_search --workers 4
python3 examples/evaluate_recording.py mit1003 --workers 4 --no-path-geometry
```

The command prints the medians below and compares them with `expected/summary.json`. The reference is the sequence at the scale of the selected radius and is not a record of what an observer looked at, so a score states how much of that sequence an encoding returns.

| Recording | Encoding | Scored | LCS | Jaccard | DTW | Fréchet |
|---|---|---:|---:|---:|---:|---:|
| Visual search | proposed | 12,392 | 0.615 | 0.748 | 2,607.5 | 157.7 |
| | I-VT | 11,987 | 0.273 | 0.716 | 2,960.9 | 157.9 |
| MIT1003 | proposed | 12,178 | 0.625 | | | |
| | I-VT | 11,819 | 0.348 | | | |

The four released detectors of the comparison are run and scored by the scripts in [`baselines/`](baselines/README.md).

Tests, which need no data:

```
python3 -m unittest tests.test_encoding
```

## Citation

The manuscript is under review and cannot be cited yet. The reference will be added here once the paper is published. Until then, please link to this repository when you use the code or the data.

If you use the visual-search data, please also cite Ehinger et al. (2009), and if you use the MIT1003 data, Judd et al. (2009).

## License

Copyright © 2026 Sangbong Yoo and Yun Jang.

The code and the object label maps are released under the [Creative Commons Attribution-NonCommercial 4.0 International License](https://creativecommons.org/licenses/by-nc/4.0/) (CC BY-NC 4.0); see `LICENSE`. They may be used, shared and adapted for research and other non-commercial purposes, provided that appropriate credit is given. Commercial use is not permitted.

The eye data of Ehinger et al. (2009) and of Judd et al. (2009) are not part of this repository and remain subject to the terms of the original datasets.
