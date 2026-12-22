# Look up an entity
<!-- agent-hint
covers: the calls of WikidataClient, what they return, errors, delay and cache
source: pywikidata/client.py, pywikidata/models.py, pywikidata/transport.py
generated: no
verify: python ../.github/scripts/check_examples.py
see: dataset.md
-->

`WikidataClient` uses the API of `www.wikidata.org`. A Q-id is the ID of one Wikidata entity, such as `Q1000001`.

## Example

This example runs offline with made-up replies.

```python
import json

import requests

from pywikidata import WikidataClient, WikidataExternalIds

SAMPLE = {
    "query": {"query": {"search": [{"title": "Q1000001"}]}},
    "wbgetentities": {"entities": {"Q1000001": {"id": "Q1000001", "claims": {
        "P345": [{"mainsnak": {"datavalue": {"value": "tt0000001"}}}],
        "P4947": [{"mainsnak": {"datavalue": {"value": "1"}}}],
    }}}},
}


def made_up_reply(url, params=None, timeout=None):
    reply = requests.Response()
    reply.status_code = 200
    reply._content = json.dumps(SAMPLE[params["action"]]).encode()
    return reply


client = WikidataClient()
client._session.get = made_up_reply

ids = client.enrich(WikidataExternalIds(imdb="tt0000001"))
print(ids.wikidata, ids.imdb, ids.tmdb_movie, ids.olid)
```

```text
Q1000001 tt0000001 1 None
```

## Calls

| Call | What it returns |
| :--- | :--- |
| `search(title, language="en", limit=5)` | A list of `WikidataSearchHit`: `id`, `label`, `description` |
| `get_external_ids(qid)` | `WikidataExternalIds`, or `None` when the Q-id does not exist |
| `find_qid(ids)` | The Q-id of the entity with that external ID, or `None` |
| `enrich(ids)` | `get_external_ids` for `ids.wikidata`, or else for the Q-id that `find_qid` gives |
| `lookup(title, language="en")` | The IDs of the first search hit, or `None` |
| `lookup_candidates(title, language="en")` | A list of the IDs of the first three search hits |

`lookup` takes the first hit. A title can name many entities, so check the `description` of `search` when it matters.

`WikidataExternalIds` has `wikidata`, `imdb`, `tmdb_movie`, `tmdb_tv`, `tvdb`, `musicbrainz_release_group`, `musicbrainz_artist`, `musicbrainz_work`, `olid`, `isbn_13`, `isbn_10` and `goodreads`. A field that the entity does not have is `None`. When an entity has more than one value, the client takes the first. It does not change an ISBN.

`find_qid` searches with one ID only: the first field that is set, in the order of the list above, `wikidata` not included.

A Q-id that was merged into another entity gives the IDs of that entity, and `wikidata` holds its new Q-id.

## Errors

| Case | What you get |
| :--- | :--- |
| No match | `None` or an empty list |
| The request fails: no answer, a timeout, or an HTTP error such as 429 | `WikidataError` |
| The reply is not JSON, or has not the expected parts | `WikidataError` |
| The API gives an error, such as `maxlag` | `WikidataError` |

So `None` and `[]` always mean that Wikidata has no match. `WikidataError` is a `RuntimeError`. The client does not try again. `lookup_candidates` raises when one of its requests fails, and gives no part of the list.

## Delay, proxy and cache

The client waits at least 0.5 seconds between requests to `www.wikidata.org`. A request has a timeout of 20 seconds, and there is no option for it. `HTTPS_PROXY` sets a proxy. `WikidataClient(user_agent=...)` sets the `User-Agent`: give one that names your program.

The cache is off by default. Set `PYWIKIDATA_HTTP_CACHE=1` to keep replies in `~/.cache/pywikidata/http`, or give a folder as the value. Set it before you make the client. An entry expires after 24 hours; `PYWIKIDATA_HTTP_CACHE_TTL` sets the seconds, and 0 keeps entries for ever. The cache also keeps an error reply such as `maxlag` ([issue 9](https://github.com/LeMetadatarr/pywikidata/issues/9)): delete the cache files to ask again.

---
[Home](index.md) · [Next →](dataset.md)
