"""A refresh that lacks rows of the old file keeps it.

A query reads live data page by page, and a change in between can skip a row.
"""
import json

import pytest
from harvestkit import run_cli

from pywikidata.harvest.wikidata_sparql import WikidataEntitiesSource


def harvest(monkeypatch, source, folder, *args, ids=("1", "2", "3")):
    monkeypatch.setattr(source, "fetch",
                        lambda self, cursor: ([{source.id_field: n} for n in ids], None))
    run_cli(source, ["--output", str(folder), "--delay", "0", *args])


def rows(folder, source, suffix=""):
    path = folder / f"{source.dataset_name or source.name}.jsonl{suffix}"
    return [json.loads(line)[source.id_field] for line in path.read_text().splitlines()]


@pytest.mark.parametrize("source", [WikidataEntitiesSource])
def test_a_missing_row_stays_in_the_old_file(tmp_path, monkeypatch, source):
    harvest(monkeypatch, source, tmp_path, "--query", "films")
    harvest(monkeypatch, source, tmp_path, "--refresh", "--query", "films", ids=("1", "3"))

    assert rows(tmp_path, source) == ["1", "3"]
    assert rows(tmp_path, source, ".kept-1") == ["1", "2", "3"]
