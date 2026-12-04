"""Create a small synthetic Parquet input inventory without downloading data."""
import argparse
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    directory = output / "synthetic"
    directory.mkdir(parents=True)
    data = {
        "recording_id": ["example-1"] * 4 + ["example-2"] * 3,
        "latitude_deg": [37.7711, 37.7712, 37.7721, None, 37.7731, 0.0, 95.0],
        "longitude_deg": [-122.4301, -122.4302, -122.4291, -122.429, -122.4281, 0.0, -122.428],
        "is_valid": [True, True, False, True, None, False, True],
    }
    shard = directory / "part-00000.parquet"
    pq.write_table(pa.table(data), shard)
    inventory = {
        "synthetic": {
            "revision": "synthetic-v1",
            "directory": "synthetic",
            "viewer": [{"path": f"data/viewer/gnss/{shard.name}", "size": shard.stat().st_size}],
            "tables": [{"path": f"data/tables/gnss/part-{name}.parquet"}
                       for name in ("example-1", "example-2")],
        }
    }
    (output / "inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")


if __name__ == "__main__":
    main()
