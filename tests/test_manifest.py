"""The manifest of the dataset names each query that did not run. Offline."""
from __future__ import annotations

import json

import pytest
from harvestkit import read_manifest
from harvestkit.manifest import why_partial
from harvestkit.engine import run_cli

from pywikidata.harvest.wikidata_sparql import (
    QUERIES, QueryError, WikidataEntitiesSource)

DATASET = "wikidata_entities"
NAMES = [f"{DATASET}.{q.name}" for q in QUERIES]


@pytest.fixture
def answers(monkeypatch):
    """One row for each query; the query with the number in ``cut`` fails."""
    state = {"cut": None, "asked": 0, "edition": 1}

    def sparql(self, query):
        if state["asked"] == state["cut"]:
            raise QueryError("cut")
        state["asked"] += 1
        return [{"item": {"value": f"http://www.wikidata.org/entity/Q{state['asked']}"},
                 "itemLabel": {"value": str(state["edition"])}}]

    monkeypatch.setattr(WikidataEntitiesSource, "_sparql", sparql)
    return state


def harvest(folder, *args):
    run_cli(WikidataEntitiesSource, ["--output", str(folder), "--delay", "0", *args])


def states(folder):
    manifest = read_manifest(DATASET, folder)
    return manifest["state"], {name: entry.get("reason") for name, entry
                               in manifest["sources"].items()}


def test_a_cut_run_is_partial_and_names_each_query_that_did_not_run(tmp_path, answers):
    assert len(set(NAMES)) == 94
    answers["cut"] = 2
    with pytest.raises(QueryError):
        harvest(tmp_path)
    assert states(tmp_path) == ("partial", {
        **dict.fromkeys(NAMES, "not started"),
        NAMES[0]: None, NAMES[1]: None, NAMES[2]: "stopped"})
    answers["cut"] = None
    harvest(tmp_path)
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))


def test_one_query_leaves_the_dataset_partial(tmp_path, answers):
    harvest(tmp_path, "--query", "films")
    assert states(tmp_path) == ("partial", {
        **dict.fromkeys(NAMES, "not started"), f"{DATASET}.films": None})


def old_folder(folder, names):
    """A finished harvest of 0.1.4a1: no manifest, checkpoints with no dataset."""
    (folder / f"{DATASET}.jsonl").write_text(
        "".join(json.dumps({"wikidata_id": f"Q{i}"}) + "\n" for i, _ in enumerate(names)))
    for name in names:
        (folder / f"{name}_checkpoint.json").write_text(
            json.dumps({"cursor": None, "total": len(names)}))


def test_an_old_finished_folder_stays_complete_and_fetches_nothing(tmp_path, answers):
    old_folder(tmp_path, NAMES)
    harvest(tmp_path)
    assert answers["asked"] == 0
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))


def test_a_refresh_of_one_query_replaces_a_dataset_of_that_query(tmp_path, answers):
    old_folder(tmp_path, [f"{DATASET}.films"])
    harvest(tmp_path, "--refresh", "--query", "films")
    assert not (tmp_path / f"{DATASET}.refresh").exists()
    assert '"Q1"' in (tmp_path / f"{DATASET}.jsonl").read_text()


def test_a_cut_refresh_of_all_queries_keeps_the_old_dataset(tmp_path, answers):
    old_folder(tmp_path, [f"{DATASET}.films"])
    old = (tmp_path / f"{DATASET}.jsonl").read_bytes()
    answers["cut"] = 60
    with pytest.raises(QueryError):
        harvest(tmp_path, "--refresh")
    assert (tmp_path / f"{DATASET}.jsonl").read_bytes() == old
    answers["cut"] = None
    harvest(tmp_path, "--refresh")
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))


OLD = f"{DATASET}_checkpoint.json"
STOPPED = {"qidx": 3, "offset": 5000}
FINISHED_OLD = {"cursor": None, "total": 1}
STOPPED_OLD = {"cursor": STOPPED, "total": 1}
#: of the wikidata_sparql.py script of metadatarr up to 0.11.0a1
METADATARR = {"offset_films": 5000, "done_films": True, "total_fetched": 1}


def one_checkpoint_folder(folder, checkpoint):
    """A harvest with one checkpoint for all queries."""
    (folder / f"{DATASET}.jsonl").write_text(
        '{"wikidata_id": "Q1", "label_en": "old"}\n{"wikidata_id": "Q900"}\n')
    (folder / OLD).write_text(json.dumps(checkpoint))


@pytest.mark.parametrize("checkpoint", [FINISHED_OLD, STOPPED_OLD, METADATARR],
                         ids=["finished", "stopped", "metadatarr"])
def test_a_refresh_puts_the_one_old_checkpoint_aside(tmp_path, answers, caplog, checkpoint):
    one_checkpoint_folder(tmp_path, checkpoint)
    harvest(tmp_path, "--refresh")
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))
    rows = [json.loads(line) for line in
            (tmp_path / f"{DATASET}.jsonl").read_text().splitlines()]
    labels = {row["wikidata_id"]: row.get("label_en") for row in rows}
    # collected again: replaced. Not collected again: harvestkit keeps it.
    assert labels["Q1"] == "1" and "Q900" in labels
    assert read_manifest(DATASET, tmp_path)["kept_rows"] == 1
    assert not (tmp_path / f"{DATASET}.refresh").exists()
    assert not (tmp_path / OLD).exists()
    assert json.loads((tmp_path / f"{OLD}.old").read_text()) == checkpoint
    assert sum(OLD in r.getMessage() for r in caplog.records) == 1


@pytest.mark.parametrize("checkpoint", [FINISHED_OLD, STOPPED_OLD],
                         ids=["finished", "stopped"])
def test_a_run_puts_the_one_old_checkpoint_aside(tmp_path, answers, checkpoint):
    one_checkpoint_folder(tmp_path, checkpoint)
    (tmp_path / f"{OLD}.old").write_text("kept")
    WikidataEntitiesSource(delay=0).run(tmp_path)
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))
    assert "Q900" in (tmp_path / f"{DATASET}.jsonl").read_text()
    assert (tmp_path / f"{OLD}.old").read_text() == "kept"
    assert json.loads((tmp_path / f"{OLD}.old.1").read_text()) == checkpoint
    assert not (tmp_path / OLD).exists()


@pytest.mark.parametrize("args, cut", [(["--refresh"], 3), (["--refresh", "--query", "films"], None)],
                         ids=["cut-refresh", "refresh-of-one-query"])
def test_a_stopped_old_harvest_stays_partial(tmp_path, answers, args, cut):
    one_checkpoint_folder(tmp_path, STOPPED_OLD)
    old = (tmp_path / f"{DATASET}.jsonl").read_bytes()
    answers["cut"] = cut
    if cut is None:
        harvest(tmp_path, *args)
    else:
        with pytest.raises(QueryError):
            harvest(tmp_path, *args)
    assert (tmp_path / f"{DATASET}.jsonl").read_bytes() == old
    assert why_partial(DATASET, tmp_path)
    assert read_manifest(DATASET, tmp_path).get("state") != "complete"
    answers["cut"] = None
    harvest(tmp_path)
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))


def test_a_finished_old_harvest_stays_complete_after_a_cut_refresh(tmp_path, answers):
    one_checkpoint_folder(tmp_path, FINISHED_OLD)
    answers["cut"] = 3
    with pytest.raises(QueryError):
        harvest(tmp_path, "--refresh")
    assert why_partial(DATASET, tmp_path) == ""


def test_an_old_checkpoint_of_the_refresh_folder_does_not_replace_the_first(tmp_path, answers):
    one_checkpoint_folder(tmp_path, FINISHED_OLD)
    folder = tmp_path / f"{DATASET}.refresh"
    folder.mkdir()
    (folder / OLD).write_text(json.dumps(STOPPED_OLD))
    harvest(tmp_path, "--refresh")
    assert not folder.exists()
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))
    kept = [json.loads(p.read_text()) for p in sorted(tmp_path.glob(f"{OLD}.old*"))]
    assert kept == [FINISHED_OLD, STOPPED_OLD]


@pytest.mark.parametrize("key", ["lost", "failed"])
def test_an_old_harvest_that_lost_pages_stays_partial(tmp_path, answers, key):
    one_checkpoint_folder(tmp_path, {**FINISHED_OLD, key: [3]})
    old = (tmp_path / f"{DATASET}.jsonl").read_bytes()
    harvest(tmp_path, "--refresh", "--query", "films")
    assert (tmp_path / f"{DATASET}.jsonl").read_bytes() == old
    assert why_partial(DATASET, tmp_path)
    assert read_manifest(DATASET, tmp_path).get("state") != "complete"


@pytest.mark.parametrize("text", ["[]", "null", "{broken"])
def test_an_old_file_that_is_not_a_checkpoint_does_not_stop_the_run(tmp_path, answers, text):
    (tmp_path / OLD).write_text(text)
    harvest(tmp_path)
    assert states(tmp_path) == ("complete", dict.fromkeys(NAMES))
    assert (tmp_path / f"{OLD}.old").read_text() == text
