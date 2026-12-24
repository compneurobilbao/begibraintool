# BEGIBRAINTOOL

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25545411.svg)](https://doi.org/10.5281/zenodo.25545411)
[![Release](https://img.shields.io/github/v/release/compneurobilbao/begibraintool?include_prereleases&label=release)](https://github.com/compneurobilbao/begibraintool/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
[![PsychoPy 2025.1.1](https://img.shields.io/badge/PsychoPy-2025.1.1-informational)](https://www.psychopy.org)
[![Python 3.10](https://img.shields.io/badge/python-3.10-informational)](https://www.python.org)

*An open-source multimodal platform for visual, oculomotor, and autonomic assessment in neuroscience research*

BEGIBRAINTOOL is a modular, PsychoPy-based research platform designed to integrate psychophysical testing, eye tracking, pupillometry, physiological recordings, and behavioral responses within a standardized experimental framework.

The platform was developed to support the investigation of visual and neurophysiological alterations in neurodegenerative diseases, particularly Alzheimer's disease and Parkinson's disease.

The current framework comprises three core assessment modules:

- Spatial vision.
- Dynamic vision and eye tracking.
- Autonomic responses to visual stimulation.

A fourth module addressing learning and decision-making is under development.

The feasibility, data completeness, and participant-reported usability of the three core modules have been evaluated in a supervised hospital-based pilot study involving 31 healthy adults.

BEGIBRAINTOOL is intended for research use. Its diagnostic performance and clinical utility in neurodegenerative populations remain to be established.

**Contents:** [Why BEGIBRAINTOOL](#why-begibraintool) · [How it works](#how-it-works) · [System overview](#system-overview) · [Installation](#installation) · [Usage](#usage) · [Project status](#project-status) · [Dissemination](#dissemination) · [How to cite](#how-to-cite) · [License](#license) · [Contact](#contact)

## Why BEGIBRAINTOOL

The aging of the population is increasing the number of people with neurodegenerative diseases, and neurologists need fast, non-invasive and personalized tools. Vision is a promising source of early biomarkers, but there is currently no comprehensive toolbox that evaluates it for the early detection of Alzheimer's and Parkinson's disease.

BEGIBRAINTOOL addresses this gap with a platform that is:

- **Modular:** run only the tests you need, in the order you choose.
- **Open source:** built on [PsychoPy](https://www.psychopy.org).
- **Multimodal:** compatible with eye-tracking and biometric sensors.
- **Configurable:** test parameters are set in the GUI and in JSON, CSV and XLSX files.
- **Multilingual:** instructions and on-screen texts in Spanish, English and Basque.
- **Scalable:** designed for research use, including multicenter and longitudinal studies.

## How it works

The battery has four modules. The first three assess visual function; the fourth, in development, studies how participants learn and make decisions.

![Modules diagram](docs/BBT_modules_2026.png)

| Module | What it assesses | Tests | Main measures | Status |
|---|---|---|---|---|
| **1. Spatial vision** | Basic and semantic visual processing | Threshold pre-test; spatial frequency, contrast and color saturation, each with basic and semantic stimuli | Accuracy, reaction time, omissions | Available |
| **2. Dynamic vision and eye tracking** | Visual attention and eye movements | Fixation stability, flicker fusion threshold, saccades and antisaccades, smooth pursuit, static and dynamic visual search | Gaze, fixations, saccades, pursuit, flicker threshold | Available |
| **3. Autonomic response** | Involuntary reactions to basic and emotional stimuli | Full-field color stimuli (pupillometry), affective images | Pupil response, heart rate variability (HRV), galvanic skin response (GSR) | Available |
| **4. Learning and decision-making** | Learning from rewards | Probabilistic reversal learning | Choices, gaze, EEG | In development |

https://github.com/user-attachments/assets/f7da092c-cc7e-4959-b946-6db2abec4cdf

*Example of Module 2, the smooth pursuit test: gaze, pupil diameter, heart rate and skin conductance of a healthy volunteer who follows the moving dot. The background dots were re-created with the settings of the test.*

### Tests

**Module 1. Spatial vision**
- **Threshold pre-test:** calibrates spatial frequency, contrast and color saturation for each participant.
- **Basic stimuli:** orientation of a grating, varying its spatial frequency, contrast or color saturation.
- **Semantic stimuli:** classification of images as living or non-living, with the same three manipulations.

**Module 2. Dynamic vision and eye tracking**
- **Fixation stability:** gaze stability with and without a fixation point.
- **Flicker fusion threshold:** frequency at which a flickering light is perceived as steady.
- **Saccades and antisaccades:** fast eye movements towards a target, or away from it.
- **Smooth pursuit:** tracking of a moving dot, with optional background noise.
- **Visual search:** finding the odd element among several, static or rotating.

**Module 3. Autonomic response**
- **Pupillometry:** pupil response to full-field color stimuli, after dark adaptation.
- **Affective images:** pupil, HRV and GSR responses to emotional images, including fear-related ones.

### Module 4: learning and decision-making (in development)

On each trial of the **probabilistic reversal learning task**, the participant opens one of two treasure chests. One is rewarded more often than the other, until the rule reverses without warning. The module will combine:

- **Eye tracking during choice:** which chest is looked at, and for how long, before deciding.
- **EEG over the medial frontal cortex (required):** brain response to wins and losses.
- **Computational modeling:** reinforcement-learning and decision models fitted to each participant (learning from gains and losses, choice consistency, perseveration, influence of attention on choice).

It is developed in collaboration with Dr. Javier Rasero (School of Data Science, University of Virginia) as part of Unai Sainz-Lugarezaresti's PhD thesis. The task builds on Bond, Rasero et al. (2023), *Competing neural representations of choice shape evidence accumulation in humans*, eLife 12:e85223 ([doi:10.7554/eLife.85223](https://doi.org/10.7554/eLife.85223)).

## System overview

![Illustration of a BEGIBRAINTOOL session: the participant, with the head on a chin rest, looks at the test screen while the operator monitors the recording. Four numbered panels show the measures](docs/figures/session_setup.jpg)

*A BEGIBRAINTOOL session. The participant looks at the test screen (orange line: gaze) while the operator monitors the recording. (1) Eye tracking: infrared camera (blue line) that detects the pupil and the corneal reflection. (2) Motor response: accuracy and reaction time, with the response pad. (3) Pulse (PPG): heart rate. (4) Sweating (EDA, also called GSR): skin conductance. Illustration created with generative AI and edited by the authors.*

### Hardware

| Component | Device | Status |
|---|---|---|
| Control computer | Windows 11 PC with PsychoPy | Tested |
| Eye tracker | Gazepoint GP3 HD (other eye trackers may be used) | Tested |
| Biometric sensors | Gazepoint biometrics: heart rate (PPG) and GSR | Tested |
| Response pad | Black Box ToolKit (BBTK) USB pad | Tested |
| Head-mounted display | – | Optional |
| Event-based camera (DVS) | Prophesee EVK4 | Side project: recording integrated, hardware setup in progress |
| EEG system | – | Planned, required for Module 4 |

### Data acquisition

The experiment orchestrates the whole session: PsychoPy presents the tests, logs events and responses, and records the connected devices.

- **Eye tracker and biometrics:** since commit [`32c61d3`](https://github.com/compneurobilbao/begibraintool/commit/32c61d3) (November 2026), PsychoPy records gaze, pupil, GSR and heart rate from Gazepoint, on its own clock. There is no need to record them separately with the Gazepoint software; only Gazepoint Control must be running.
- **DVS camera:** since `v1.0.0-beta.1`, PsychoPy also records the event-based camera, when it is detected and enabled in the GUI.

> **Pilot study:** it was carried out before these features existed (tag [`v1.0-pilot`](https://github.com/compneurobilbao/begibraintool/tree/v1.0-pilot)). Eye-tracker and biometric data were recorded separately with the Gazepoint software, which keeps them synchronized with each other, and aligned offline with the PsychoPy logs using the session and routine timestamps. The DVS camera is a side project: it was not used in the pilot study, the validation or the article.

## Installation

**Requirements:** Windows 11 and PsychoPy 2025.1.1 standalone (Python 3.10), the version used in the pilot study.

**1. Clone the repository**

```bash
git clone https://github.com/compneurobilbao/begibraintool.git
cd begibraintool
```

**2. Check the dependencies.** PsychoPy standalone already includes every package the experiment needs. To confirm that the versions match, run this from the repository folder:

```bash
"C:\Program Files\PsychoPy\python.exe" -m pip install -r requirements.txt
```

Every line should answer "Requirement already satisfied". The scripts and notebooks that prepare the stimulus images need two more packages, listed in `requirements-stimuli.txt`; they are not needed to run the experiment.

> **Note:** the stimulus images (`src/images/` and the affective images dataset) are not included in this repository. The tests that use them will not run without them.

## Usage

Open `src/begiBrainDemo.psyexp` in PsychoPy Builder and press **Run**. The configuration GUI opens first.

### Session options

![Configuration GUI, with its main areas numbered](docs/tutorial/A_gui_numbered.png)

*Main areas of the configuration GUI.*

- **Protocol:** a JSON file with the GUI configuration. With *Load last protocol at start* ticked, the last protocol used is loaded the next time the GUI opens, and the window title says so.
- **Test order:** drag the selected tests or use the arrows. A module moves as a whole, and each test moves within its module. The GUI shows a warning if the threshold pre-test ends up after a block that needs its thresholds.
- **Detected devices:** response pad, eye tracker, eye-tracker biometrics (a valid dial value in Gazepoint Control) and DVS camera, checked every 5 s. EEG is listed but not integrated yet.

### Window modes

The monitor and the window mode are remembered on each computer.

- **Borderless full-screen window (default):** covers the whole monitor at its native resolution, and Gazepoint or OBS can capture it. Its timing is worse: do not use it for saccades, antisaccades or reaction times.
- **Full screen:** gives the best timing. Screen capture tools, such as Gazepoint's live view, cannot see it.
- **Small window:** for testing only.
- **Builder window:** the previous 1920×1080 window. Its size is in physical pixels, so on a 4K monitor it covers a quarter of the screen.

In every mode, the window never draws more images than the monitor shows. When it opens, it checks its frame rate, and if the driver ignores vertical sync it waits for the monitor's refresh before each image. The data file records `monitor_refresh_hz`, `flip_rate_measured` and `frame_pacing`.

### Eye-tracker recording

Start Gazepoint Control before the session: BEGIBRAINTOOL connects to it and records every sample. The onset and offset of every routine are also sent to the Gazepoint `USER` field. The recording can be turned off in the advanced options.

### DVS camera recording (side project, in progress)

The session can also be recorded with an event-based camera (Prophesee EVK4). The recording is integrated in the software, while the hardware setup is still being improved.

1. Install the Metavision SDK in `C:\Program Files\Prophesee`.
2. Close Metavision Studio, which otherwise holds the camera.
3. In the GUI, tick the advanced option *Record DVS camera*. It is available only while the camera is detected.
4. Optionally, choose a bias file next to the option (default: `src/config_data/biases.bias`).

The camera records in its own process (`src/python_scripts/dvs_recorder.py`).

### Output files

`<data>` is the name of the PsychoPy data file of the session.

| File | Content | Available since |
|---|---|---|
| `<data>_protocol_order.csv` | Order of the tests in the session, which the experiment reads | `v1.0.0-beta.1` |
| `<data>_events.csv` | Onset and offset of every routine | `32c61d3` |
| `<data>_gazepoint.csv` | Every eye-tracker and biometric sample, on the PsychoPy clock | `32c61d3` |
| `<data>_dvs.raw` | Raw event stream of the DVS camera | `v1.0.0-beta.1` |
| `<data>_dvs.bias` | Biases the camera had | `v1.0.0-beta.1` |
| `<data>_dvs_sync.csv` | Camera clock against the PsychoPy clock. `dvs_recorder.dvs_to_psychopy()` converts camera timestamps, correcting offset and drift | `v1.0.0-beta.1` |
| `<data>_dvs.csv` | One event per row (`x,y,p,t`, with `t` in camera microseconds, no header). Converted from the RAW file in the background after the session, and several times larger | `v1.0.0-beta.1` |

## Project status

BEGIBRAINTOOL is under active development. We are validating its components and establishing solid data collection protocols.

Next steps:

- Optimization of the modules and integration with databases.
- Automated preprocessing and feature extraction pipelines.
- Clinical validation with patients of different neurodegenerative profiles.
- Improvement of the DVS camera hardware setup.
- Implementation of Module 4 with synchronized EEG, and computational modeling with the UVA School of Data Science.

## Dissemination

### Posters

- **OHBM 2026:** Organization for Human Brain Mapping Annual Meeting, Bordeaux, France.
- **AAIC 2025:** Alzheimer's Association International Conference, Toronto, Canada.

### Talks

BEGIBRAINTOOL and eye tracking for the early detection of neurodegenerative diseases have also been presented in talks in the Basque Country, for clinical and university audiences. Highlights:

- *Uses of eye tracking*. MIND 2026 conference, Bilbao (2026).
- *BegiBrainTool: cuantificando la visión para entender el cerebro*. Jornada de Neurociencia, Hospital de Basurto, Bilbao (Feb 2026).
- *Eye Tracking for Early Detection of Neurodegenerative Diseases: Data Management, Feature Extraction and Predictive Analytics*. Master en Computación y Sistemas Inteligentes (Machine Learning course), Universidad de Deusto (Nov 2025).
- *Eye tracking para la detección temprana de enfermedades neurodegenerativas*. Foro Vasco de Electromedicina, Escuela de Ingenieros de Bilbao (UPV/EHU) (Nov 2024).

### Outreach

- U. Sainz Lugarezaresti, [*Los ojos, una ventana al cerebro: lo que la visión puede contarnos sobre el alzhéimer y el párkinson*](https://www.fundacionmuyinteresante.org/los-ojos-una-ventana-al-cerebro-lo-que-la-vision-puede-contarnos-sobre-el-alzheimer-y-el-parkinson.html), Fundación Muy Interesante, December 2026 (in Spanish).

## How to cite

If you use BEGIBRAINTOOL in your work, please cite the version you used (see [CITATION.cff](CITATION.cff)):

U. Sainz-Lugarezaresti, A. Erramuzpe and I. Gabilondo, "BEGIBRAINTOOL: An Open-Source Modular Platform for Multidomain Visual, Oculomotor, and Autonomic Assessment," version 1.0.0-beta.1, Zenodo, 2026. https://doi.org/10.5281/zenodo.25545412

```bibtex
@software{BegiBrainTool,
  title = {{BEGIBRAINTOOL}: An Open-Source Modular Platform for Multidomain Visual, Oculomotor, and Autonomic Assessment},
  author = {Sainz-Lugarezaresti, Unai and Erramuzpe, Asier and Gabilondo, Iñigo},
  year = {2026},
  publisher = {Zenodo},
  version = {1.0.0-beta.1},
  doi = {10.5281/zenodo.25545412},
  url = {https://doi.org/10.5281/zenodo.25545412}
}
```

The DOI [10.5281/zenodo.25545411](https://doi.org/10.5281/zenodo.25545411) represents all versions and always leads to the latest one. The reference to the article will be added when it is published.

BEGIBRAINTOOL runs on PsychoPy. Please also cite PsychoPy, as its authors ask ([psychopy.org](https://www.psychopy.org/about/index.html)):

> Peirce, J. W., Gray, J. R., Simpson, S., MacAskill, M. R., Höchenberger, R., Sogo, H., Kastman, E., Lindeløv, J. (2019). PsychoPy2: experiments in behavior made easy. *Behavior Research Methods*. [10.3758/s13428-018-01193-y](https://doi.org/10.3758/s13428-018-01193-y)

## License

BEGIBRAINTOOL is free software released under the [GNU General Public License v3.0](LICENSE) (GPL-3.0), the same license as [PsychoPy](https://www.psychopy.org), on which it is built.

## Contact

Researchers, clinicians and developers are welcome to contribute. Write to unai.sainz.bc@gmail.com.
