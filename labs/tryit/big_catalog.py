"""Module 2.5, lesson 13 (extra): send the small catalog to a real one, OpenMetadata.

    python3 labs/tryit/mini_catalog.py        # writes catalog.json
    python3 labs/tryit/big_catalog.py         # sends it to http://localhost:8585 and searches there

It uses only OpenMetadata's web API and the first login that every new installation has. Safe to run twice.
"""
import base64
import json
import urllib.error
import urllib.parse
import urllib.request

API = "http://localhost:8585/api/v1/"
token = None


def call(method, path, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(API + path, data, headers, method=method), timeout=60) as r:
            return json.loads(r.read() or "{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path}: {e.code} {e.read().decode()[:300]}")
    except OSError:
        raise SystemExit("Nothing answers at http://localhost:8585. Is OpenMetadata running, and did you wait two minutes?")


login = {"email": "admin@open-metadata.org", "password": base64.b64encode(b"admin").decode()}
token = call("POST", "users/login", login)["accessToken"]

# a table lives in a schema, a schema in a database, a database in a service. PUT makes it, or changes it
call("PUT", "services/databaseServices", {"name": "kopiku", "serviceType": "CustomDatabase",
     "connection": {"config": {"type": "CustomDatabase", "sourcePythonClass": "none"}}})
call("PUT", "databases", {"name": "warehouse", "service": "kopiku"})
call("PUT", "databaseSchemas", {"name": "main", "database": "kopiku.warehouse"})

KINDS = {"VARCHAR": "STRING", "BIGINT": "BIGINT"}
catalog = json.load(open("catalog.json", encoding="utf-8"))
ids = {}
for name, entry in catalog.items():
    columns = [{"name": c, "dataType": KINDS.get(kind, "UNKNOWN"), "description": note}
               for c, (kind, note) in entry["columns"].items()]
    body = {"name": name, "databaseSchema": "kopiku.warehouse.main", "description": entry["about"], "columns": columns}
    if entry["owner"]:                                       # the owner is a team, not a person
        team = call("PUT", "teams", {"name": entry["owner"], "teamType": "Group"})
        body["owners"] = [{"id": team["id"], "type": "team"}]
    table = call("PUT", "tables", body)
    ids[name] = table["id"]
for name, entry in catalog.items():
    for source in entry["built_from"]:
        call("PUT", "lineage", {"edge": {"fromEntity": {"id": ids[source], "type": "table"},
                                         "toEntity": {"id": ids[name], "type": "table"}}})
print(len(ids), "tables sent")

for word in ("revenue", "email"):
    found = call("GET", "search/query?" + urllib.parse.urlencode({"q": word, "index": "table_search_index"}))
    print(f"search {word!r}:", sorted(hit["_source"]["name"] for hit in found["hits"]["hits"]))
lineage = call("GET", f"lineage/table/{ids['orders']}?upstreamDepth=1&downstreamDepth=1")
print("built from orders:", [node["name"] for node in lineage["nodes"]])
