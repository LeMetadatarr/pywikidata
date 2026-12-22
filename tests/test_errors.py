"""A failed request raises; it never becomes no match or a complete harvest. No network."""
import json

import pytest
import requests

import pywikidata
from pywikidata import WikidataClient, WikidataExternalIds
from pywikidata.harvest import wikidata_sparql as sparql
from pywikidata.harvest.wikidata_sparql import QUERY_INDEX, WikidataEntitiesSource


def _response(status=200, body=""):
    r = requests.Response()
    r.status_code, r._content, r.url = status, body.encode(), "https://x/"
    r.encoding = "utf-8"
    return r


class Session:
    """Answers each request with ``reply(params)``."""

    def __init__(self, reply):
        self.reply, self.headers, self.asked = reply, {}, []

    def get(self, url, params=None, **kwargs):
        self.asked.append(params)
        answer = self.reply(params)
        if answer is None:
            raise requests.Timeout("timed out")
        return answer


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(sparql.time, "sleep", lambda s: None)


def _rows(*ids):
    return _response(body=json.dumps({"results": {"bindings": [
        {"item": {"value": f"http://www.wikidata.org/entity/{i}"}} for i in ids]}}))


def _source(reply, *queries):
    source = WikidataEntitiesSource(delay=0)
    source.queries = [QUERY_INDEX[q] for q in queries]
    session = Session(reply)
    source.session = lambda: session
    return source, session


FAILURES = {
    "500": _response(500), "429": _response(429), "503": _response(503), "timeout": None,
    "not-json": _response(body="<html>busy</html>"),
    "cut": _response(body='{"results": {"bindings": [{"item": {"value": "a"}},'
                          'java.util.concurrent.TimeoutException'),
    "no-results": _response(body="{}"),
}


@pytest.mark.parametrize("failure", FAILURES)
def test_a_failed_query_raises_and_is_asked_again(tmp_path, failure):
    def reply(params):
        return _rows("Q1") if "Q11424" in params["query"] else FAILURES[failure]

    source, _ = _source(reply, "films", "tv_series")
    with pytest.raises(RuntimeError, match="failed 3 times"):
        source.run(tmp_path)

    source, session = _source(lambda params: _rows("Q2"), "films", "tv_series")
    assert source.run(tmp_path) == 2
    assert len(session.asked) == 1  # films is complete, only the failed query


def test_each_query_has_its_own_checkpoint(tmp_path):
    for number, query in enumerate(["films", "tv_series"], 1):
        source, session = _source(lambda params: _rows(f"Q{number}"), query)
        assert source.run(tmp_path) == number
        assert len(session.asked) == 1
    assert (tmp_path / "wikidata_entities.films_checkpoint.json").exists()
    assert (tmp_path / "wikidata_entities.jsonl").exists()


def test_an_old_checkpoint_is_not_used_and_adds_no_row_twice(tmp_path, caplog):
    (tmp_path / "wikidata_entities_checkpoint.json").write_text('{"cursor": null}')
    (tmp_path / "wikidata_entities.jsonl").write_text('{"wikidata_id": "Q1"}\n')

    source, _ = _source(lambda params: _rows("Q1", "Q2"), "films")
    assert source.run(tmp_path) == 2
    assert "older version" in caplog.text
    assert source.name == "wikidata_entities"


def _client(reply):
    client = WikidataClient()
    client._session = Session(reply)
    return client


CALLS = {
    "search": lambda c: c.search("x"),
    "ids": lambda c: c.get_external_ids("Q1"),
    "find": lambda c: c.find_qid(WikidataExternalIds(imdb="tt1")),
    "lookup": lambda c: c.lookup("x"),
    "candidates": lambda c: c.lookup_candidates("x"),
}

BAD = {
    "500": _response(500), "timeout": None, "not-json": _response(body="<html/>"),
    "api-error": _response(body='{"error": {"code": "maxlag", "info": "wait"}}'),
    "other-json": _response(body='{"detail": "blocked"}'),
}


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("bad", BAD)
def test_a_failed_request_raises(call, bad):
    with pytest.raises(pywikidata.WikidataError):
        CALLS[call](_client(lambda params: BAD[bad]))


@pytest.mark.parametrize("reply", [
    '{"error": {"code": "no-such-entity", "info": "x"}}',
    '{"entities": {"Q999": {"id": "Q999", "missing": ""}}, "success": 1}',
], ids=["no-such-entity", "missing"])
def test_an_unknown_qid_gives_none(reply):
    client = _client(lambda params: _response(body=reply))
    assert client.get_external_ids("Q999") is None
    assert client.enrich(WikidataExternalIds(wikidata="Q999")) is None


def test_no_match_is_empty_or_none():
    search = _client(lambda params: _response(body='{"search": []}'))
    assert search.search("x") == [] and search.lookup("x") is None
    find = _client(lambda params: _response(body='{"query": {"search": []}}'))
    assert find.find_qid(WikidataExternalIds(imdb="tt1")) is None


@pytest.mark.parametrize("key", ["Q1", "Q2"], ids=["keyed-by-old", "keyed-by-new"])
def test_a_merged_qid_gives_the_entity_it_was_merged_into(key):
    body = {"entities": {key: {
        "id": "Q2", "redirects": {"from": "Q1", "to": "Q2"},
        "claims": {"P345": [{"mainsnak": {"datavalue": {"value": "tt1"}}}]}}}}
    ids = _client(lambda params: _response(body=json.dumps(body))).get_external_ids("Q1")
    assert (ids.wikidata, ids.imdb) == ("Q2", "tt1")
