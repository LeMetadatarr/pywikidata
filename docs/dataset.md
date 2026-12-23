# Harvest a dataset
<!-- agent-hint
covers: the harvest command, resume, errors, the row fields and publication
source: pywikidata/harvest/__init__.py, pywikidata/harvest/wikidata_sparql.py
generated: no
verify: python ../.github/scripts/check_examples.py
see: client.md
-->

`pywikidata-harvest` runs more than 90 SPARQL queries on the Wikidata Query Service. All queries write to one file, `wikidata_entities.jsonl`, one JSON object for each entity.

## Command

```bash
pywikidata-harvest --list
pywikidata-harvest wikidata_entities --list-queries
pywikidata-harvest wikidata_entities --query films --limit 1000 --output out
```

| Option | Effect |
| :--- | :--- |
| `--query NAME` | Runs one query. Without it, all queries run |
| `--output DIR` | The folder of the data and the checkpoints. Default `~/.cache/metadatarr/scrapers` |
| `--limit N` | Stops when the file has `N` rows or more. It stops after a whole page, so the file can have thousands of rows more |
| `--delay S` | Seconds between requests. Default 2 |

`--limit` counts all rows of the file, those of earlier runs too.

## Resume

Each query has its own checkpoint, `wikidata_entities.<query>_checkpoint.json`. A run that stopped goes on from the last saved page. A query that is complete fetches nothing, and a warning names its checkpoint. To harvest it again, delete that checkpoint. Rows that are in the file are not added again, so a new run does not update old rows. When rows are missing from the file, the run raises `MissingDataError`. `--accept-gap` goes on.

A file with the name `wikidata_entities_checkpoint.json` is the one checkpoint of an older version. The harvest renames it to `wikidata_entities_checkpoint.json.old` (`.old.1` and so on when that name is in use), with a warning, and does not use it. The `wikidata_sparql.py` script of `metadatarr` up to 0.11.0a1 wrote a file with the same name. When you still run that script on the same folder, give it the renamed file back before its next run. The same applies after a downgrade to 0.1.2a1 or older: without its file name back, that harvest starts from zero.

When the harvest in the renamed file stopped, each query without a checkpoint gets one that is not complete. The dataset stays `partial`, and `--refresh --query` keeps the old data, until each query is complete.

## Complete or partial

`wikidata_entities_manifest.json` says whether the dataset is `complete` or `partial`, and gives the state of each query. It is `complete` only when each query reached its end. A query that did not run is `not started`, so a harvest with `--query` leaves a new dataset `partial`. `publish` pushes a partial dataset with a warning, and `--require-complete` refuses it.

`--refresh` collects again and replaces the dataset when the refresh is complete. With `--query`, it waits for that query and for the queries that the dataset has. After `--refresh --query NAME`, the manifest lists that query and the queries that have a checkpoint. When that is one query, it says `complete` until the next run, which lists all queries. This is so also after a finished harvest of an older version, whose one file is renamed.

`--refresh` collects all again and replaces the dataset. When rows of the old file are not in the new one, the old file stays as `wikidata_entities.jsonl.kept-1`, or the next free number, with a warning. A row can be missing because the data changed while the query read it page by page.

## Errors

A query is tried three times. After HTTP 429 the harvest waits for the time that the reply names, and after HTTP 503 it waits 30 seconds. A cut answer, which the service gives on its own time limit, counts as a failure. After three failures the run raises `QueryError`, a `RuntimeError`, and the later queries do not run. The next run goes on from the failed page.

## Rows

This example runs offline with a made-up answer. The same entity comes two times, with two genres.

```python
import json
from pathlib import Path

from pywikidata.harvest.wikidata_sparql import QUERY_INDEX, WikidataEntitiesSource

item = {"value": "http://www.wikidata.org/entity/Q1000001"}
label = {"value": "Sample Film"}
answer = [{"item": item, "itemLabel": label, "genreLabel": {"value": genre}} for genre in ("drama", "comedy")]

source = WikidataEntitiesSource()
source.queries = [QUERY_INDEX["films"]]
source._sparql = lambda query: answer
print(source.run(Path("out")))

for line in open("out/wikidata_entities.jsonl"):
    row = json.loads(line)
    print(row["wikidata_id"], row["entity_type"], row["label_en"], row["genre"])
```

```text
1
Q1000001 film Sample Film drama
```

The file has one row for each `wikidata_id`. So a row keeps one genre, one country and one director, and an entity that two queries find, such as a person who is a director and a screenwriter, has the `entity_type` of the first query only.

Every row has `wikidata_id`, `label_en`, `description_en` and `entity_type`. The other fields depend on the query, and a field can be `null`.

| Fields | Found in rows of |
| :--- | :--- |
| `birth_year`, `death_year`, `gender`, `nationality` | People |
| `year`, `start_year`, `end_year`, `country`, `language`, `genre`, `director`, `duration_min` | Works |
| `imdb_id`, `tmdb_id`, `thetvdb_id`, `isbn` | Films, series and books |
| `mb_artist_id`, `mb_release_group_id`, `spotify_artist_id`, `spotify_album_id`, `spotify_track_id`, `spotify_show_id` | Music, podcasts and Spotify queries |
| `inception_year`, `dissolved_year`, `website`, `city` | Organizations and places |
| `parent_genre` | Genre lists |

Most name fields have a second field with the Q-id, such as `director_qid`.

## Publish

`harvestkit` can push the file to Hugging Face. Install the extra `hf` and log in to Hugging Face first. The push needs a licence ID, and Wikidata is `cc0-1.0`.

```bash
python -m harvestkit.publish --name wikidata_entities --output out --license cc0-1.0 --source-name Wikidata --source-url https://www.wikidata.org --repo your-name/wikidata-entities
```

The dataset is private unless you add `--public`. Without `--repo`, the target is in the `LeData` organization. The command pushes the dataset card first and the data after it. `--dry-run` checks the file and pushes nothing.

---
[← Look up an entity](client.md) · [Home](index.md)
