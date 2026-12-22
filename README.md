# pywikidata
<!-- agent-hint
covers: what pywikidata is, how to install it and one first call
source: pywikidata/client.py, pywikidata/harvest/wikidata_sparql.py, pyproject.toml
generated: no
verify: python ../.github/scripts/check_examples.py
see: docs/index.md
-->

pywikidata reads [Wikidata](https://www.wikidata.org). It has two parts. `WikidataClient` finds an entity by title or by an external ID, and returns the IDs that other catalogs give to it. `pywikidata-harvest` runs a fixed set of SPARQL queries on the Wikidata Query Service and writes one JSONL file about films, music, books, games and more. Neither part needs a key.

pywikidata does not write to Wikidata. It has no call for your own SPARQL query, and the client returns no labels, dates or other facts of an entity, only external IDs.

You are responsible for the terms of [Wikidata](https://www.wikidata.org/wiki/Wikidata:Data_access).

## Install

You need Python 3.11 or later. pywikidata is not on PyPI. The `pywikidata` package on PyPI is a different project, by another author, so do not install that one. Install from a clone.

```bash
git clone https://github.com/LeMetadatarr/pywikidata
cd pywikidata
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow .
```

To publish a harvest to Hugging Face, add the extra `hf`: `uv pip install --prerelease=allow ".[hf]"`. The extra `stealth` installs `unblock_requests`, which pywikidata does not use: it changes no call and no exception.

## Quickstart

This example runs offline: it gives the client a made-up reply in place of Wikidata.

```python
import requests

from pywikidata import WikidataClient


def made_up_reply(url, params=None, timeout=None):
    reply = requests.Response()
    reply.status_code = 200
    reply._content = b'{"search": [{"id": "Q1000001", "label": "Sample Film", "description": "made-up film"}]}'
    return reply


client = WikidataClient()
client._session.get = made_up_reply

for hit in client.search("Sample Film"):
    print(hit.id, hit.label, "|", hit.description)
```

```text
Q1000001 Sample Film | made-up film
```

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Documentation index](docs/index.md) | The reading order |
| [Look up an entity](docs/client.md) | The client calls, errors, delay and cache |
| [Harvest a dataset](docs/dataset.md) | The command, resume, row fields, publish |

## License

The code is Apache-2.0. The data of Wikidata is under CC0.
