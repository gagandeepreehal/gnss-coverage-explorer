"""Verify offline inventory, grid counts and excluded rows via the two CLIs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
with TemporaryDirectory() as directory:
    inputs = Path(directory) / "inputs"
    output = Path(directory) / "generated"
    subprocess.run([sys.executable, str(ROOT / "examples/make_sample.py"), str(inputs)], check=True)
    subprocess.run([sys.executable, str(ROOT / "build_map.py"), str(inputs), str(output)], check=True)
    data = (output / "density.json").read_bytes()
    provenance = json.loads((output / "provenance.json").read_text())
    assert json.loads(data) == [[37.771, -122.43, 2], [37.772, -122.429, 1], [37.773, -122.428, 1]]
    source = provenance["sources"]["synthetic"]
    assert source["recordings"] == 2 and source["mapped_position_rows"] == 4
    assert source["recordings_without_valid_positions"] == ["example-2"]
    assert source["included_invalid_or_missing_validity_rows"] == 2
    assert source["excluded_unusable_coordinate_rows"] == 3
    assert provenance["density_sha256"] == hashlib.sha256(data).hexdigest()
    inventory = json.loads((inputs / "inventory.json").read_text())
    inventory["synthetic"]["tables"].pop()
    (inputs / "inventory.json").write_text(json.dumps(inventory))
    failure = subprocess.run([sys.executable, str(ROOT / "build_map.py"), str(inputs), str(output)],
                             capture_output=True, text=True)
    assert failure.returncode != 0 and "recording IDs differ" in failure.stderr
print("Offline GNSS grid, manifest, and recording inventory checks passed")
