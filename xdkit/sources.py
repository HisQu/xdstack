"""Requirement sources. Each adapter returns normalized CQ records:

  {id, source, ref, catalogue, question, type, answer, sparql, group, tags}

`xd pull` writes them to `<tests root>/cqs.json`, sorted by id, so a pull is a
reviewable diff. Adapters only read; nothing is written back to a source.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

from .config import Config


def _env(cfg: Config, spec: dict) -> dict:
    env = dict(os.environ)
    if f := spec.get("env_file"):
        path = cfg.root / f
        if path.exists():
            for line in path.read_text().splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return env


def _http(method: str, url: str, body=None, token: str | None = None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    if token:
        req.add_header("Authorization", token)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def cqmanager(cfg: Config, name: str, spec: dict) -> list[dict]:
    """CQ Manager (HisQu). Reads one project's questions with their exampleAnswer."""
    env = _env(cfg, spec)
    try:
        base = env[spec.get("url_env", "CQM_URL")].rstrip("/")
        user, pw = env[spec.get("user_env", "CQM_USER")], env[spec.get("password_env", "CQM_PASSWORD")]
    except KeyError as e:
        raise SystemExit(f"source {name}: missing {e} (set it in the environment or in env_file)") from None
    token = _http("POST", f"{base}/users/login", {"email": user, "password": pw})["token"]
    out = []
    for q in _http("GET", f"{base}/questions/by_project/{spec['project']}", token=token):
        if q.get("deletedAt"):
            continue
        cat = q.get("cqCatalogueIdentifier")
        out.append({
            "id": f"{spec.get('prefix', '')}{cat or q['id'][:8]}",
            "source": name, "ref": q["id"], "catalogue": cat,
            "question": (q.get("question") or "").strip(),
            "type": q.get("type"),
            "answer": (q.get("exampleAnswer") or "").strip() or None,
            "sparql": (q.get("sparqlQuery") or "").strip() or None,
            "group": (q.get("group") or {}).get("name"),
            "tags": sorted(t.get("name") for t in q.get("tags") or []),
        })
    return out


def markdown(cfg: Config, name: str, spec: dict) -> list[dict]:
    """A markdown catalog. `pattern` is a regex with groups `id` and `question`."""
    pat = re.compile(spec.get("pattern", r"^\*\*(?P<id>CQ-[A-Z]+\d+)\.\*\*\s*(?P<question>.+)$"), re.M)
    text = (cfg.root / spec["path"]).read_text(encoding="utf-8")
    out = []
    for m in pat.finditer(text):
        q = re.sub(r"\s*\*\(.*?\)\*\s*", " ", m["question"]).strip()
        out.append({"id": f"{spec.get('prefix', '')}{m['id']}", "source": name, "ref": spec["path"],
                    "catalogue": m["id"], "question": q, "type": spec.get("type"), "answer": None,
                    "sparql": None, "group": spec.get("group"), "tags": []})
    return out


ADAPTERS = {"cqmanager": cqmanager, "markdown": markdown}


def pull(cfg: Config, only: list[str] | None = None) -> list[dict]:
    records: dict[str, dict] = {}
    if cfg.snapshot.exists():
        records = {r["id"]: r for r in json.loads(cfg.snapshot.read_text(encoding="utf-8"))}
    for name, spec in cfg.sources.items():
        if only and name not in only:
            continue
        kind = spec.get("kind", name)
        if kind not in ADAPTERS:
            raise SystemExit(f"source {name}: unknown kind {kind!r} (one of {sorted(ADAPTERS)})")
        fresh = ADAPTERS[kind](cfg, name, spec)
        records = {k: v for k, v in records.items() if v["source"] != name}
        for r in fresh:
            if r["id"] in records:
                r["id"] = f"{r['id']}~{r['ref'][:8]}"
            records[r["id"]] = r
    out = sorted(records.values(), key=lambda r: r["id"])
    cfg.snapshot.parent.mkdir(parents=True, exist_ok=True)
    cfg.snapshot.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def load(cfg: Config) -> list[dict]:
    return json.loads(cfg.snapshot.read_text(encoding="utf-8")) if cfg.snapshot.exists() else []
