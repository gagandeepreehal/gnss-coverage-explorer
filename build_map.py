"""Aggregate GNSS Viewer shards from the datasets in an input inventory.

Input directory must contain inventory.json and one directory per dataset,
with the complete data/viewer/gnss shard set. Requires numpy and pyarrow.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq


def aggregate(root, name, inventory):
    cells = Counter()
    recordings = Counter()
    valid_recordings = Counter()
    mapped_recordings = Counter()
    valid_positions = 0
    included_invalid = 0
    total = 0
    accepted = 0
    invalid = 0
    invalid_coordinates = 0
    inputs = []
    for item in inventory["viewer"]:
        path = root / inventory.get("directory", name) / Path(item["path"]).name
        if path.stat().st_size != item["size"]:
            raise ValueError(f"Incomplete input {path}")
        inputs.append({"path": item["path"], "bytes": item["size"],
                       "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        columns = ["recording_id", "latitude_deg", "longitude_deg", "is_valid"]
        for batch in pq.ParquetFile(path).iter_batches(columns=columns):
            table = batch.to_pydict()
            lat = np.array(table["latitude_deg"], dtype=float)
            lon = np.array(table["longitude_deg"], dtype=float)
            validity = np.array(table["is_valid"], dtype=object) == True
            coordinates = (np.isfinite(lat) & np.isfinite(lon) &
                           (np.abs(lat) <= 90) & (np.abs(lon) <= 180) &
                           ((lat != 0) | (lon != 0)))
            use = coordinates
            valid_positions += int((validity & coordinates).sum())
            included_invalid += int((~validity & coordinates).sum())
            total += len(lat)
            invalid += int((~validity).sum())
            invalid_coordinates += int((~coordinates).sum())
            accepted += int(use.sum())
            recordings.update(table["recording_id"])
            valid_recordings.update(r for r, keep in zip(table["recording_id"], validity & coordinates) if keep)
            mapped_recordings.update(r for r, keep in zip(table["recording_id"], use) if keep)
            # Retain the full coordinate extent, including invalid-flagged fixes.
            grid = np.rint(np.column_stack((lat[use], lon[use])) * 1000).astype(np.int64)
            keys, counts = np.unique(grid, axis=0, return_counts=True)
            cells.update({tuple(key): int(count) for key, count in zip(keys, counts)})
    expected = {Path(item["path"]).stem.removeprefix("part-") for item in inventory["tables"]}
    if set(recordings) != expected:
        raise ValueError(f"{name}: GNSS recording IDs differ from the complete source-table inventory")
    stats = {
        "revision": inventory["revision"],
        "source_directory": inventory.get("source_directory", "data/viewer/gnss"),
        "shards": len(inputs), "recordings": len(recordings),
        "recordings_with_valid_positions": len(valid_recordings),
        "recordings_without_valid_positions": sorted(recordings.keys() - valid_recordings.keys()),
        "rows_scanned": total, "mapped_position_rows": accepted,
        "valid_position_rows": valid_positions,
        "included_invalid_or_missing_validity_rows": included_invalid,
        "recordings_with_mapped_positions": len(mapped_recordings),
        "invalid_or_missing_validity_rows": invalid,
        "excluded_unusable_coordinate_rows": invalid_coordinates,
        "occupied_cells": len(cells), "inputs": inputs,
    }
    print(name, json.dumps({k: v for k, v in stats.items()
                            if k not in ("inputs", "recordings_without_valid_positions")}), flush=True)
    return cells, stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    inventory = json.loads((args.input / "inventory.json").read_text())
    combined = Counter()
    sources = {}
    if not inventory:
        raise ValueError("The input inventory has no datasets")
    for release, source_inventory in inventory.items():
        cells, sources[release] = aggregate(args.input, release, source_inventory)
        combined.update(cells)
    points = [[int(lat) / 1000, int(lon) / 1000, count]
              for (lat, lon), count in sorted(combined.items())]
    args.output.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(points, separators=(",", ":")) + "\n").encode()
    (args.output / "density.json").write_bytes(data)
    manifest = {
        "method": "All inventory-listed Viewer GNSS rows; all validity flags included; finite WGS84 coordinates within global ranges, excluding (0,0). Counts aggregated by nearest 0.001 degree cell.",
        "unit": "GNSS message rows with usable coordinates",
        "grid_degrees": 0.001,
        "display": "Square-root count intensity, smoothed by Leaflet.heat. Message density depends on sampling rate and time spent in each cell.",
        "sources": sources, "occupied_cells": len(points),
        "mapped_position_rows": sum(combined.values()),
        "included_invalid_or_missing_validity_rows": sum(s["included_invalid_or_missing_validity_rows"] for s in sources.values()),
        "density_sha256": hashlib.sha256(data).hexdigest(),
    }
    (args.output / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
