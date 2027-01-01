"""Offline, bounded API shape inventory; does not capture, replay or connect."""
from collections import Counter, defaultdict
import json
import re
import sys

MAX_BYTES = 256 * 1024
MAX_OBS = 500
MAX_FIELDS = 40
METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
TYPES = {"string", "integer", "number", "boolean", "object", "array", "null"}
SEGMENT = re.compile(r"[A-Za-z][A-Za-z_-]{0,47}\Z")
PLACEHOLDER = re.compile(r"\{[A-Za-z][A-Za-z0-9_]{0,31}\}\Z")
FIELD = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,47}\Z")
SUSPICIOUS = re.compile(r"password|passwd|secret|token|credential|authorization|cookie|email|phone|api[_-]?key|private[_-]?key", re.I)

def exact(o, keys):
    if type(o) is not dict or set(o) != keys:
        raise ValueError("schema")
def unique(pairs):
    o = {}
    for k, v in pairs:
        if k in o:
            raise ValueError("duplicate key")
        o[k] = v
    return o
def route_template(r):
    if type(r) is not str or not 1 <= len(r) <= 180 or not r.startswith("/") or SUSPICIOUS.search(r):
        raise ValueError("route")
    if r == "/":
        return r
    parts = r[1:].split("/")
    if len(parts) > 12 or any(not (SEGMENT.fullmatch(p) or PLACEHOLDER.fullmatch(p)) for p in parts):
        raise ValueError("route template")
    return r
def field_map(o):
    if type(o) is not dict or len(o) > MAX_FIELDS:
        raise ValueError("fields")
    for name, kind in o.items():
        if type(name) is not str or not FIELD.fullmatch(name) or SUSPICIOUS.search(name):
            raise ValueError("field name")
        if type(kind) is not str or kind not in TYPES:
            raise ValueError("field type")
    return o
def summarize(batch):
    result = {}
    for side in ("request_fields", "response_fields"):
        observed = defaultdict(Counter)
        for row in batch:
            for name, kind in row[side].items():
                observed[name][kind] += 1
        result[side] = {name:{"types":dict(sorted(cnt.items())),
            "observations_present":sum(cnt.values()),
            "observations_missing":len(batch)-sum(cnt.values()),
            "multiple_observed_types":len(cnt)>1} for name,cnt in sorted(observed.items())}
    return result
def infer(doc):
    exact(doc, {"version","scope","observations"})
    if type(doc["version"]) is not int or doc["version"] != 1 or doc["scope"] not in ("owned_test","permissioned_test"):
        raise ValueError("scope")
    rows = doc["observations"]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_OBS:
        raise ValueError("observation count")
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        exact(row, {"route","method","status","request_fields","response_fields"})
        route=route_template(row["route"])
        method=row["method"]; status=row["status"]
        if type(method) is not str or method not in METHODS or type(status) is not int or not 100 <= status <= 599:
            raise ValueError("method or status")
        field_map(row["request_fields"]); field_map(row["response_fields"])
        groups[(route,method)][status].append(row)
    endpoints=[]
    for (route, method), statuses in sorted(groups.items()):
        endpoints.append({"route_template":route,"method":method,"observed_count":sum(map(len,statuses.values())),
            "observed_statuses":[{"status":status,"count":len(batch),**summarize(batch)} for status,batch in sorted(statuses.items())]})
    return {"observation_count":len(rows),"route_method_count":len(endpoints),"endpoints":endpoints,
            "network_used":False,"live_contract_verified":False,"security_verified":False,
            "limitations":["Field omission is not proof of absence or optionality.","Only supplied sanitized observations are represented.","Review source documentation before integration."]}
def parse(raw):
    if not 1 <= len(raw) <= MAX_BYTES:
        raise ValueError("size")
    return infer(json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant"))))
def main():
    try:
        out=parse(sys.stdin.buffer.read(MAX_BYTES+1))
    except (ValueError,TypeError,UnicodeError,RecursionError,OverflowError):
        print(json.dumps({"status":"invalid_input","network_used":False}))
        return 2
    print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))
    return 0
if __name__ == "__main__":
    sys.exit(main())
