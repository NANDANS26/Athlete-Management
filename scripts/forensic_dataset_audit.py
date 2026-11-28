import pandas as pd
import numpy as np
import json
import hashlib
import os

print("=== 1. FILE INSPECTION ===")
proc_path = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
raw_path = "backend/ml/data/raw/open_athletics_combine_longitudinal.csv"
manifest_path = "backend/ml/data/processed/split_manifest.json"

df_proc = pd.read_csv(proc_path)
df_raw = pd.read_csv(raw_path)

print(f"Raw dataset rows: {len(df_raw)}, athletes: {df_raw['athlete_uuid'].nunique()}")
print(f"Processed dataset rows: {len(df_proc)}, athletes: {df_proc['athlete_uuid'].nunique()}")

print("\nRaw sports:")
print(df_raw['sport'].value_counts())

print("\nProcessed sports:")
print(df_proc['sport'].value_counts())

with open(manifest_path, 'r') as f:
    manifest = json.load(f)

print("\n=== 2. SPLIT MANIFEST CONTENTS ===")
print(json.dumps(manifest, indent=2))

print("\n=== 3. REPRODUCING SPLITS USING train.py LOGIC ===")
unique_athletes = df_proc["athlete_uuid"].unique()
rng = np.random.RandomState(42)
shuffled = rng.permutation(unique_athletes)

n_total = len(unique_athletes)
n_train = int(n_total * 0.70)
n_val = int(n_total * 0.15)

train_aths = set(shuffled[:n_train])
val_aths = set(shuffled[n_train:n_train+n_val])
test_aths = set(shuffled[n_train+n_val:])

df_train = df_proc[df_proc["athlete_uuid"].isin(train_aths)].copy()
df_val = df_proc[df_proc["athlete_uuid"].isin(val_aths)].copy()
df_test = df_proc[df_proc["athlete_uuid"].isin(test_aths)].copy()

print(f"Train: {len(df_train)} rows, {len(train_aths)} athletes")
print(f"Val:   {len(df_val)} rows, {len(val_aths)} athletes")
print(f"Test:  {len(df_test)} rows, {len(test_aths)} athletes")

print("\nActual Test Sport Distribution (train.py random permutation):")
print(df_test['sport'].value_counts())

print("\nActual Val Sport Distribution (train.py random permutation):")
print(df_val['sport'].value_counts())

print("\nActual Train Sport Distribution (train.py random permutation):")
print(df_train['sport'].value_counts())

print("\n=== 4. CHECKING FeaturePipeline.split_data ===")
from backend.ml.features.pipeline import FeaturePipeline
fp = FeaturePipeline(random_seed=42)
df_train_fp, df_val_fp, df_test_fp = fp.split_data(df_proc)
print("FeaturePipeline.split_data test sport distribution:")
print(df_test_fp['sport'].value_counts())
print("FeaturePipeline.split_data test rows:", len(df_test_fp), "athletes:", df_test_fp['athlete_uuid'].nunique())
