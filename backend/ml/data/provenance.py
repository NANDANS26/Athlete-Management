"""
Data provenance and audit logging utilities.
Generates cryptographic checksums and records ingestion run receipts.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Dict, Any, List


def calculate_sha256(file_path: str) -> str:
    """Compute SHA-256 checksum of a data file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            sha.update(chunk)
    return sha.hexdigest()


def record_provenance_manifest(
    dataset_name: str,
    version: str,
    raw_file_path: str,
    total_raw_rows: int,
    valid_rows: int,
    rejected_rows: int,
    error_summary: List[Dict[str, Any]],
    output_manifest_path: str,
) -> Dict[str, Any]:
    """Generate and write a provenance receipt manifest."""
    manifest = {
        "dataset_name": dataset_name,
        "version": version,
        "raw_file_path": raw_file_path,
        "raw_file_sha256": calculate_sha256(raw_file_path) if os.path.exists(raw_file_path) else None,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "total_raw_rows": total_raw_rows,
        "valid_rows": valid_rows,
        "rejected_rows": rejected_rows,
        "acceptance_rate_pct": round((valid_rows / total_raw_rows * 100), 2) if total_raw_rows > 0 else 0,
        "error_count": len(error_summary),
        "errors_sample": error_summary[:20],
    }
    
    os.makedirs(os.path.dirname(output_manifest_path), exist_ok=True)
    with open(output_manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        
    return manifest
