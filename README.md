# GNSS Coverage Explorer

Build and view a GNSS message-density map from one or more compatible datasets. Coordinates are counted in 0.001° cells. Rows flagged invalid are included when their coordinates are usable; density reflects both sampling rate and time spent in each cell.

This tool was used to create GNSS coverage maps for the [INDUS-AD dataset](https://huggingface.co/datasets/gagandeepreehal/indus-ad). It can be repurposed for other datasets with the input layout described below and adjusted to suit different mapping needs.

## Quick start

Use Python 3.12. Supply a Hugging Face dataset ID for each source you want on the map. Sign in with `hf auth login` first if a source is gated or private.

~~~sh
python -m pip install -r requirements.txt
python prepare_inputs.py inputs --repo OWNER/DATASET
python build_map.py inputs generated
python -m http.server 8000 --bind 127.0.0.1
~~~

Open [the local map](http://localhost:8000/). Repeat `--repo OWNER/DATASET` to combine sources. The map uses OpenStreetMap tiles, so the basemap requires an internet connection.

## Input format

`prepare_inputs.py` works with Hugging Face datasets that have GNSS Viewer Parquet files in `data/viewer/gnss/` and corresponding source-table files in `data/tables/gnss/`. Viewer shards need `recording_id`, `latitude_deg`, `longitude_deg`, and `is_valid` columns. Source-table filenames identify the recordings covered by the Viewer shards.

Preparation resolves each dataset's current commit and downloads only its GNSS Viewer Parquet files. It writes `inputs/inventory.json` with the resolved revision, Viewer paths and sizes, and source-table paths. To use files you already have, provide the same inventory and put each Viewer's shard under the inventory entry's `directory`, using its basename.

`build_map.py` checks file sizes and recording coverage, then writes `generated/density.json` and `generated/provenance.json`. The `inputs/` and `generated/` folders are ignored by Git. Leaflet and Leaflet.heat are included with their license files.

## Offline example

Create a local input inventory from synthetic data. This exercises the same
Parquet and grid builder used for the released coverage map.

~~~sh
python examples/make_sample.py inputs
python build_map.py inputs generated
python tests/smoke.py
~~~

The sample combines two recordings into three occupied cells. It includes
usable invalid-flagged fixes and excludes null, out-of-range and zero-pair
coordinates. Check the resulting counts, input hashes and recording coverage in
`generated/provenance.json`. The existing Leaflet viewer reads these files
through the same local web server shown in Quick start.
