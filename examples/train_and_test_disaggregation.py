# -----------------------------------------------------------------------------
# Author: Synne Krekling Lien
# Contact: synne.lien@sintef.no
# Date: 23.02.2026
# Repository: https://github.com/synnekreklinglien/COF-tool
#
# Example workflow for training and testing the CofDisaggregation module
# for supervised estimation of electricity used for heating from aggregated
# electric smart meter time series data.
#
# The script shows how to:
# 1) Load example building time series data (Trea format) and clean inputs
# 2) Extract disaggregation features and prepare the target variable (ElBoil)
# 3) Split buildings into training and test sets at building level
# 4) Train a disaggregation model and evaluate predictions on the test set
#
# Example data sources:
# - COFACTOR-Drammen dataset (buildings: 6404, 6414, 6418)
#   https://doi.org/10.1038/s41597-025-04708-3
# - COFACTOR-SBHUB-Oslo dataset (buildings: 8112, 8138)
#   https://doi.org/10.1016/j.dib.2025.112288
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Imports
# -----------------------------------------------------------------------------
import sys
import random
from pathlib import Path
import json # added
import pandas as pd # added

PROJECT_ROOT = Path(__file__).resolve().parents[1]  # .../COF-tool
sys.path.insert(0, str(PROJECT_ROOT))

import modules.CofClassification.lib.ReadtreaData as treaData
import modules.CofDisaggregation.lib.CofDisaggregationDisaggregate as CofDisaggregationDisaggregate
import modules.CofDisaggregation.lib.CofDisaggregationFeatureExtraction as CofDisaggregationFeatureExtraction


# -----------------------------------------------------------------------------
# Load example data and clean inputs
#
# In this example, all buildings are schools with electric boilers.
# ElImp (imported electricity) is an input variable, while ElBoil
# (electricity use for the electric boiler) is the target variable.
# -----------------------------------------------------------------------------
file_path = PROJECT_ROOT / "data" / "all"
output_path = PROJECT_ROOT / "data" / "train_test_output" # added

buildings_meta, buildings_ts = treaData.readAllcsvsFromFolder(f"{file_path}/", ext="txt")

# # Clean input data:
# # - Replace NaN with 0
# # - Clip negative values to 0 for ElImp and ElBoil
# for building, df in buildings_ts.items():
#     for col in ["ElImp", "ElBoil"]:
#         if col in df.columns:
#             df[col] = df[col].fillna(0).clip(lower=0)

# -----------------------------------------------------------------------------
# Clean input data & standardize total energy (ElImp) and heating target (Y)
#
# - Electric-heated (EH): Total energy = ElImp; Heating target Y = ElBoil + ElHP
# - District-heated (NEH): Total energy = ElImp + HtDH; Heating target Y = HtDH
# -----------------------------------------------------------------------------
METER_COLS = ["ElImp", "ElBoil", "ElHP", "HtDH"]

for building, df in buildings_ts.items():
    # 1. Clean all relevant energy meter columns (replace NaN with 0, clip < 0)
    for col in METER_COLS:
        if col in df.columns:
            df[col] = df[col].fillna(0).clip(lower=0)

    # 2. Construct standardized target "Y" and total energy input "ElImp"
    has_eh_submeter = ("ElBoil" in df.columns) or ("ElHP" in df.columns)
    has_dh_meter = "HtDH" in df.columns

    if has_eh_submeter:
        el_boil = df["ElBoil"] if "ElBoil" in df.columns else 0
        el_hp = df["ElHP"] if "ElHP" in df.columns else 0
        df["Y"] = el_boil + el_hp
        # Note: ElImp already includes heating + non-heating electricity

    elif has_dh_meter:
        df["Y"] = df["HtDH"]
        # Synthesize total building energy so ElImp mirrors an all-electric main meter
        df["ElImp"] = df["ElImp"] + df["HtDH"]

# -----------------------------------------------------------------------------
# Feature extraction and target preparation
#
# - Extract features for all buildings (based on the original data, e.g., Tout, ElImp, timestamp)
# removed - Store ElBoil as the target by renaming it to "Y"
# - Store standardized heating target "Y"
# -----------------------------------------------------------------------------
buildings_FE = CofDisaggregationFeatureExtraction.get_extracted_features_from_building_dict(buildings_ts)

buildings_Y = {
    # building: df["ElBoil"].rename("Y")
    building: df["Y"] # modified to use "Y" column directly
    for building, df in buildings_ts.items()
    if "Y" in df.columns
}

# -----------------------------------------------------------------------------
# Train/test split (by buildings)
#
# Shuffle buildings, then split into train and test sets for both features and targets.
# -----------------------------------------------------------------------------

RANDOM_SEED = 42 # added
random.seed(RANDOM_SEED) # added

buildings = list(set(buildings_FE) & set(buildings_Y))
random.shuffle(buildings)

train_share = 0.7
split_idx = int(train_share * len(buildings))

train_buildings = buildings[:split_idx]
test_buildings = buildings[split_idx:]

split_manifest = { # added
    "train_buildings": train_buildings,
    "test_buildings": test_buildings,
    "random_seed": RANDOM_SEED,
    "train_share": train_share,
    "n_train_buildings": len(train_buildings),
    "n_test_buildings": len(test_buildings)
}

with open(output_path / "train_test_split_manifest.json", "w") as f: # added
    json.dump(split_manifest, f, indent=4)

buildings_FE_train = {b: buildings_FE[b] for b in train_buildings}
buildings_FE_test = {b: buildings_FE[b] for b in test_buildings}

buildings_Y_train = {b: buildings_Y[b] for b in train_buildings}
buildings_Y_test = {b: buildings_Y[b] for b in test_buildings}


# -----------------------------------------------------------------------------
# Train the disaggregation model on the training set
#
# The model used in this example is CatBoost (see module implementation).
# -----------------------------------------------------------------------------
model_name = "CatBoost_70_30" # added
disaggregation_model = CofDisaggregationDisaggregate.train_disaggregation_model(
    buildings_FE_train,
    buildings_Y_train,
    model_name=model_name, # added
    savedir = output_path # added
)

print(f"Disaggregation model trained and saved to {output_path / model_name}") # added

# -----------------------------------------------------------------------------
# Predict on the test set (one building at a time)
# -----------------------------------------------------------------------------
preds_test = {}
for building in buildings_Y_test:
    preds_test[building] = CofDisaggregationDisaggregate.disaggregate_feature_extracted_building(
        buildings_FE_test[building],
        disaggregation_model,
    )

# -----------------------------------------------------------------------------
# Evaluate performance and plot measured vs predicted heating electricity
# -----------------------------------------------------------------------------
performance_test = {}
for building in buildings_Y_test:

    if "timestamp" in buildings_ts[building].columns:
        ts = pd.to_datetime(buildings_ts[building]["timestamp"])
    else:
        ts = None

    performance_test[building] = CofDisaggregationDisaggregate.evaluate_disaggregation(
        buildings_Y_test[building],
        preds_test[building],
        False,       # make_plots
        building,   # building_id
        timestamps=ts, # timestamps for plotting, added
        tout = buildings_ts[building]["Tout"] if "Tout" in buildings_ts[building].columns else None, # added
        building_category = buildings_meta[building]["BuildingCategory"] if building in buildings_meta and "BuildingCategory" in buildings_meta[building] else None, # added
    )

    df_performance = pd.DataFrame.from_dict(performance_test, orient="index") # added
    df_performance.index.name = "building_id" # added
    print(f"Performance metrics for building {building}:\n{df_performance.loc[building]}") # added