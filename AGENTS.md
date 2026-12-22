# pywikidata

A Wikidata API client and a SPARQL harvester.

## Map

| Path | Holds |
| :--- | :--- |
| `pywikidata/client.py` | `WikidataClient` and `WikidataError` |
| `pywikidata/models.py` | Search hit and external IDs |
| `pywikidata/transport.py` | Delay and disk cache of the client |
| `pywikidata/harvest/wikidata_sparql.py` | The queries and the harvest source |
| `tests/` | Tests that need no network |

## Commands

```bash
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow -e ".[test]"
pytest -m "not live"
git clone https://github.com/LeMetadatarr/.github ../.github  # once
python ../.github/scripts/check_examples.py
```

The examples of the README and `docs/` are checked by the shared checker in [LeMetadatarr/.github](https://github.com/LeMetadatarr/.github). CI calls it in `.github/workflows/docs.yml`.

## Rules

- A failed request raises. `None` or an empty result means no match.
- The harvest saves a checkpoint only after a whole answer.
- Never edit `pywikidata/version.py` or `CHANGELOG.md`. The release workflows write them.
