"""A refresh of the same query drops a removed row; a changed query keeps the old file."""
import json

from harvestkit import run_cli

from pywikidata.harvest import wikidata_sparql as sparql

SOURCE = sparql.WikidataEntitiesSource


def harvest(monkeypatch, folder, *args, ids=("Q1", "Q2", "Q3")):
    monkeypatch.setattr(SOURCE, "fetch",
                        lambda self, cursor: ([{"wikidata_id": n} for n in ids], None))
    run_cli(SOURCE, ["--output", str(folder), "--delay", "0", "--query", "films", *args])


def rows(folder, suffix=""):
    path = folder / f"wikidata_entities.jsonl{suffix}"
    return [json.loads(line)["wikidata_id"] for line in path.read_text().splitlines()]


def test_the_same_query_drops_a_removed_row_and_keeps_no_file(tmp_path, monkeypatch):
    harvest(monkeypatch, tmp_path)
    harvest(monkeypatch, tmp_path, "--refresh", ids=("Q1", "Q3"))

    assert rows(tmp_path) == ["Q1", "Q3"]
    assert not list(tmp_path.glob("*.kept-*"))


def test_a_changed_query_keeps_the_old_file(tmp_path, monkeypatch):
    harvest(monkeypatch, tmp_path)
    changed = sparql.QUERY_INDEX["films"]._replace(chunk=1)
    monkeypatch.setitem(sparql.QUERY_INDEX, "films", changed)
    harvest(monkeypatch, tmp_path, "--refresh", ids=("Q1",))

    assert rows(tmp_path, ".kept-1") == ["Q1", "Q2", "Q3"]
