"""
Data connectors for loading raw athletic datasets.
Supports CSV, JSON, and dictionary streams.
"""

import csv
import json
import os
from typing import List, Dict, Any


def load_csv(file_path: str) -> List[Dict[str, Any]]:
    """Load raw records from a CSV file."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Source file not found: {file_path}")
    
    records = []
    with open(file_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append(dict(row))
    return records


def load_json(file_path: str) -> List[Dict[str, Any]]:
    """Load raw records from a JSON file."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Source file not found: {file_path}")
        
    with open(file_path, mode="r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, list):
            return data
        elif isinstance(data, dict) and "records" in data:
            return data["records"]
        else:
            raise ValueError("Unexpected JSON structure: expected list or object with 'records' key")
