# cof-tool-eval
evaluation dossier
## Setup

Clone the repository:

```bash
git clone https://github.com/synnekreklinglien/COF-tool.git
cd COF-tool
```

Create and activate a separate environment named `cof-tool`, then install the required packages from `requirements.txt`:

```bash
conda create -n cof-tool python
conda activate cof-tool
pip install -r requirements.txt
```

## Repository and module structure

The repository is organized into Python packages. Each `.py` file groups related functions, while `resources/` contains the trained models and supporting data used by those functions.

```text
COF-tool/
├── modules/
│   ├── CofClassification/
│   │   ├── lib/
│   │   │   ├── ReadtreaData.py
│   │   │   ├── CofClassifyFeatureExtraction.py
│   │   │   └── CofClassifyClassify.py
│   │   └── resources/            # classifier model, heating labels, load profiles
│   └── CofDisaggregation/
│       ├── lib/
│       │   ├── CofDisaggregationFeatureExtraction.py
│       │   └── CofDisaggregationDisaggregate.py
│       └── resources/            # disaggregation model
├── examples/                     # example and training/evaluation scripts
├── app/                          # web application
├── hf_backend/                   # inference backend
├── data/                         # example and research datasets
└── requirements.txt              # Python package dependencies
```

## Requirements/reproduction guide

- Input building files must follow the treASURE format: a building-information section and an hourly time series with a `TimeStamp` column, an electricity-load column (`ElImp`, `ElTot`, or `X`), and outdoor temperature (`Tout`).
- For this evaluation workflow, put the input files and trained model in the paths described below. Keep the packaged model and supporting resource files under their respective module `resources/` directories.
- **CofClassification is a prerequisite for CofDisaggregation.** The disaggregation feature-extraction code imports the classification package's data reader and classification routines, so keep both modules available in the environment when running disaggregation.
- In the evaluation script, CofClassification runs twice: first while reading/processing the files used for testing, and again during sensitivity analysis. Each run takes about 20 minutes and may take longer, so allow at least 40 minutes for both runs.
- `ReadtreaData.py` reads treASURE building files. The feature-extraction modules turn hourly building data into model inputs; the classification and disaggregation modules provide functions to train, load, apply, and evaluate their respective models.

## Data and model files

From the project root, create these folders:

```text
data/train_test_set
data/train_test_output
```

These correspond to:

```python
file_path = PROJECT_ROOT / "data" / "train_test_set"
output_path = PROJECT_ROOT / "data" / "train_test_output"
```

Place all data files in `data/train_test_set/`. Place the retrained model, `catboost_split_70_30.cbm`, in `data/train_test_output/`.
