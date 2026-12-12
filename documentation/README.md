# Documentation

This folder contains collection architecture plans and logbooks (Jupyter notebooks)
about experiments related to digitizing the Bolton-Brush Collection.

## Collection architecture and delivery

Start with [Collection components and delivery milestones](architecture/README.md).

- **Components:** [data import](architecture/data-import.md),
  [data acquisition](architecture/data-acquisition.md) and
  [data consumption](architecture/data-consumption.md).
- **Shared contract:** [record and storage rules](architecture/record-storage.md).
- **Milestones:** phase 1,
  [automated, faster and less error-prone scanning](architecture/milestone-1.md), and
  phase 2, [facilitate data consumption](architecture/milestone-2.md).

The component documents cover their areas as a whole across milestones, including open
questions. The milestone documents define the expected implementation for each delivery:
M1 is mostly acquisition-oriented and M2 mostly consumption-oriented. They do not
require everything described in their corresponding component documents.

## GUI mockups

- [Dental study model scanning](mockups/dental-model-scanning/README.md): a clickable
  static HTML example and Mermaid flow illustrating a possible driver-backed 3D scanning
  loop. It is not an authoritative specification and may contain design issues,
  including in its progress presentation.

## AutoSplit Logbook

This repository provides methods for splitting single TIFF scans containing two X-rays
into individual images, focused on the BB-Collection’s xray scans.

### Objective

The goal is to develop a reliable approach to separate double X-ray scans before
DICOMization.

### Approaches

#### 1. Classic Image Processing

Uses enhancement (noise reduction, brightness/contrast) and feature detection (edges,
lines) for unsupervised splitting.

- **Pros**: No labeled data required; runs unsupervised.
- **Cons**: Less robust; works best on consistent images.

#### 2. Machine Learning / Deep Learning

Trains a neural network to automatically split X-rays.

- **Pros**: Robust to object variation and background noise.
- **Cons**: Requires labeled training data; full deep learning approach has yet to be
  evaluated.

#### 3. Hybrid Approach

Combines classic image processing with a deep learning classification model.

- **Pros**: Simple but effective; leverages strengths of both methods.
- **Cons**: Still requires labeled data for the deep learning component; however,
  labeling for a classification model is generally easier and less time-consuming than
  labeling for an image segmentation model, as it involves assigning a single label to
  an entire image rather than annotating each pixel.

### Experiment

The complete experiment and code can be found in the Jupyter notebook:

📄 [AutoSplit Logbook](autosplit_logbook.ipynb)

### Running Locally

To run the notebook, set up a Python environment and install the required dependencies:

1. Create and activate a virtual environment:

   ```bash
   python -m venv .env
   source .env/bin/activate  # or `.env\Scripts\activate` on Windows
   ```

1. Install the dependencies:

   ```bash
   pip install torch torchvision torchaudio fastai opencv-python jupyterlab ipywidgets
   ```

You can now run the notebook and experiment with splitting X-ray scans.

______________________________________________________________________

When this feature branch is merged, the README will be updated with chapters/sections
about other notebooks found in these different feature branches.
