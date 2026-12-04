"""Fetch released GNSS Viewer Parquet and write the builder input inventory."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from huggingface_hub import HfApi, RepoFile, hf_hub_download

def get_parquet_files(api, repo, revision, directory):
    return [
        {"path": entry.path, "size": entry.size}
        for entry in api.list_repo_tree(
            repo, path_in_repo=directory, recursive=True, revision=revision, repo_type="dataset"
        )
        if isinstance(entry, RepoFile) and entry.path.endswith(".parquet")
    ]


def prepare_release(api, repo, output):
    name = repo.replace("/", "__")
    revision = api.dataset_info(repo, revision="main").sha
    if not revision:
        raise ValueError(f"Could not resolve {repo}")
    viewer = get_parquet_files(api, repo, revision, "data/viewer/gnss")
    tables = get_parquet_files(api, repo, revision, "data/tables/gnss")
    if not viewer or not tables:
        raise ValueError(f"Missing GNSS inventory in {repo}")
    names = [Path(item["path"]).name for item in viewer]
    if len(set(names)) != len(names):
        raise ValueError(f"Duplicate Viewer shard filename in {repo}")

    def download(item):
        filename = hf_hub_download(repo, item["path"], revision=revision, repo_type="dataset")
        target = output / name / Path(item["path"]).name
        target.symlink_to(Path(filename).absolute())

    (output / name).mkdir()
    with ThreadPoolExecutor() as pool:
        list(pool.map(download, viewer))
    return {"repository": repo, "directory": name, "revision": revision,
            "viewer": viewer, "tables": tables}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the input inventory")
    parser.add_argument("--repo", action="append", required=True,
                        help="Hugging Face dataset ID (OWNER/NAME); repeat for multiple datasets")
    args = parser.parse_args()
    if len(set(args.repo)) != len(args.repo):
        parser.error("Each --repo must be unique")
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*", repo)
           for repo in args.repo):
        parser.error("Each --repo must be an OWNER/NAME dataset ID")
    args.output.mkdir(parents=True)
    api = HfApi()
    inventory = {repo: prepare_release(api, repo, args.output) for repo in args.repo}
    (args.output / "inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")


if __name__ == "__main__":
    main()
