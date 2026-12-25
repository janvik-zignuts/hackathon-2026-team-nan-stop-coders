"""Build the one-page API and database reference from the code on the shared branch.

Imports the FastAPI app and SQLAlchemy models to read their definitions. It does not
start a server, open a database connection or send a request.

Exit codes: 0 built, 10 nothing changed, 11 refused (the message says why).
"""

import argparse
import hashlib
import html
import importlib
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

METHODS = ("get", "post", "put", "patch", "delete")
NO_CHANGE, REFUSED = 10, 11
HISTORY_LIMIT = 100
DATA = re.compile(r'<script type="application/json" id="live-docs-data">(.*?)</script>', re.S)


def refuse(message: str) -> None:
    print(f"REFUSED: {message}")
    sys.exit(REFUSED)


def git(*args: str, check: bool = True) -> str:
    done = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and done.returncode:
        refuse(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout.strip()


# --- OpenAPI -----------------------------------------------------------------


class Spec:
    def __init__(self, spec: dict):
        self.spec = spec

    def resolve(self, schema: dict) -> dict:
        while "$ref" in schema:
            target = self.spec
            for part in schema["$ref"].removeprefix("#/").split("/"):
                target = target[part]
            schema = {**target, **{k: v for k, v in schema.items() if k != "$ref"}}
        if len(schema.get("allOf", [])) == 1:
            rest = {k: v for k, v in schema.items() if k != "allOf"}
            schema = {**self.resolve(schema["allOf"][0]), **rest}
        return schema

    def split_null(self, schema: dict) -> tuple[dict, bool]:
        schema = self.resolve(schema)
        options = schema.get("anyOf") or schema.get("oneOf")
        if not options:
            return schema, False
        real = [o for o in options if o.get("type") != "null"]
        nullable = len(real) < len(options)
        if len(real) == 1:
            rest = {k: v for k, v in schema.items() if k not in ("anyOf", "oneOf")}
            return {**self.resolve(real[0]), **rest}, nullable
        return {**schema, "anyOf": real}, nullable

    def type_of(self, schema: dict) -> str:
        schema, _ = self.split_null(schema)
        if "const" in schema:
            return json.dumps(schema["const"])
        if "enum" in schema:
            return " | ".join(json.dumps(v) for v in schema["enum"])
        if "anyOf" in schema or "oneOf" in schema:
            return " or ".join(self.type_of(o) for o in schema.get("anyOf") or schema["oneOf"])
        kind = schema.get("type", "any")
        if kind == "array":
            return f"array of {self.type_of(schema.get('items', {}))}"
        return f"{kind} ({schema['format']})" if "format" in schema else str(kind)

    @staticmethod
    def rules(schema: dict) -> str:
        names = {
            "minLength": "min length", "maxLength": "max length", "pattern": "pattern",
            "minimum": "min", "maximum": "max", "exclusiveMinimum": "more than",
            "exclusiveMaximum": "less than", "minItems": "min items",
            "maxItems": "max items", "default": "default",
        }  # fmt: skip
        found = [
            f"{label} {json.dumps(schema[key]) if key == 'default' else schema[key]}"
            for key, label in names.items()
            if schema.get(key) is not None
        ]
        return ", ".join(found)

    def fields(self, schema: dict, prefix: str = "", seen: tuple = ()) -> list[dict]:
        ref = schema.get("$ref")
        if ref in seen:
            return []
        seen = (*seen, ref) if ref else seen
        schema, _ = self.split_null(schema)
        if schema.get("type") == "array":
            return self.fields(schema.get("items", {}), f"{prefix}[]", seen)
        rows = []
        for option in schema.get("anyOf") or schema.get("oneOf") or []:
            rows += [r for r in self.fields(option, prefix, seen) if r not in rows]
        required = schema.get("required", [])
        for name, child in schema.get("properties", {}).items():
            path = f"{prefix}.{name}" if prefix else name
            real, nullable = self.split_null(child)
            rows.append(
                {
                    "name": path,
                    "type": self.type_of(child),
                    "required": name in required,
                    "nullable": nullable,
                    "rules": self.rules(real),
                    "note": real.get("description", ""),
                }
            )
            child_ref = child.get("$ref")
            if child_ref not in seen or child_ref is None:
                rows += self.fields(child, path, seen)
        return rows

    def example(self, schema: dict, seen: tuple = ()):
        ref = schema.get("$ref")
        if ref in seen:
            return {}
        seen = (*seen, ref) if ref else seen
        schema, _ = self.split_null(schema)
        if "example" in schema:
            return schema["example"]
        if schema.get("examples"):
            return schema["examples"][0]
        for key in ("const", "default"):
            if schema.get(key) is not None:
                return schema[key]
        if schema.get("enum"):
            return schema["enum"][0]
        options = schema.get("anyOf") or schema.get("oneOf")
        if options:
            return self.example(options[0], seen)
        kind = schema.get("type")
        if kind == "object" or "properties" in schema:
            return {k: self.example(v, seen) for k, v in schema.get("properties", {}).items()}
        if kind == "array":
            return [self.example(schema.get("items", {}), seen)]
        formats = {
            "uuid": "550e8400-e29b-41d4-a716-446655440000",
            "date-time": "2026-01-31T09:30:00Z",
            "date": "2026-01-31",
            "email": "name@example.com",
        }
        if kind == "string":
            return formats.get(schema.get("format"), "text")
        return {"integer": 1, "number": 1.0, "boolean": True}.get(kind)

    def body(self, content: dict, status: str | None = None) -> dict | None:
        for media, value in (content or {}).items():
            schema = value.get("schema", {})
            sample = value.get("example")
            if sample is None and value.get("examples"):
                sample = next(iter(value["examples"].values())).get("value")
            if sample is None:
                sample = self.example(schema)
            if status and status.isdigit() and isinstance(sample, dict) and "status_code" in sample:
                sample = {**sample, "status_code": int(status)}
            return {
                "media": media,
                "fields": self.fields(schema),
                "example": json.dumps(sample, indent=2, ensure_ascii=False, default=str),
            }
        return None

    def endpoints(self) -> list[dict]:
        found = []
        default_security = self.spec.get("security", [])
        for path, item in self.spec.get("paths", {}).items():
            for method in METHODS:
                op = item.get(method)
                if not op:
                    continue
                params = [self.resolve(p) for p in item.get("parameters", []) + op.get("parameters", [])]
                responses = []
                for status, response in op.get("responses", {}).items():
                    response = self.resolve(response)
                    responses.append(
                        {
                            "status": status,
                            "note": response.get("description", ""),
                            "body": self.body(response.get("content"), status),
                        }
                    )
                request = self.resolve(op["requestBody"]) if "requestBody" in op else {}
                found.append(
                    {
                        "key": f"{method.upper()} {path}",
                        "method": method.upper(),
                        "path": path,
                        "id": op.get("operationId", ""),
                        "group": (op.get("tags") or ["other"])[0],
                        "summary": op.get("summary", ""),
                        "note": op.get("description", ""),
                        "deprecated": bool(op.get("deprecated")),
                        "auth": bool(op.get("security", default_security)),
                        "params": [
                            {
                                "name": p["name"],
                                "in": p["in"],
                                "type": self.type_of(p.get("schema", {})),
                                "required": bool(p.get("required")),
                                "rules": self.rules(self.split_null(p.get("schema", {}))[0]),
                                "note": p.get("description", ""),
                            }
                            for p in params
                        ],
                        "request": self.body(request.get("content")),
                        "responses": sorted(responses, key=lambda r: r["status"]),
                    }
                )
        return sorted(found, key=lambda e: (e["group"], e["path"], METHODS.index(e["method"].lower())))


# --- Database ----------------------------------------------------------------


def read_tables(base) -> list[dict]:
    from sqlalchemy.dialects import postgresql

    dialect = postgresql.dialect()
    classes = {m.local_table.name: m.class_ for m in base.registry.mappers if m.local_table is not None}
    tables = []
    for table in base.metadata.sorted_tables:
        cls = classes.get(table.name)
        doc = (cls.__dict__.get("__doc__") or "") if cls else ""
        columns = []
        for column in table.columns:
            keys = [f"{fk.column.table.name}.{fk.column.name}" for fk in column.foreign_keys]
            default = column.server_default
            columns.append(
                {
                    "name": column.name,
                    "type": column.type.compile(dialect=dialect),
                    "nullable": bool(column.nullable),
                    "primary": bool(column.primary_key),
                    "references": keys[0] if keys else "",
                    "unique": bool(column.unique),
                    "default": str(getattr(default, "arg", "")) if default is not None else "",
                    "note": column.comment or "",
                }
            )
        indexes = []
        for index in table.indexes:
            where = index.dialect_options["postgresql"].get("where")
            indexes.append(
                {
                    "name": str(index.name),
                    "columns": [getattr(c, "name", None) or str(c) for c in index.expressions],
                    "unique": bool(index.unique),
                    "where": str(where) if where is not None else "",
                }
            )
        module = cls.__module__.split(".") if cls else []
        tables.append(
            {
                "name": table.name,
                "model": cls.__name__ if cls else "",
                "group": module[-2] if len(module) > 1 else "shared",
                "note": table.comment or " ".join(doc.split()),
                "columns": columns,
                "indexes": sorted(indexes, key=lambda i: i["name"]),
            }
        )
    return sorted(tables, key=lambda t: (t["group"], t["name"]))


# --- Written notes -----------------------------------------------------------


def inline(text: str) -> str:
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if len(part) > 2 and part[0] == part[-1] == "`":
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        part = html.escape(part)
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        part = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', part)
        out.append(re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", part))
    return "".join(out)


def markdown(text: str) -> str:
    """Small Markdown subset. Everything is escaped, so notes cannot add markup."""
    lines, out, i = text.splitlines(), [], 0
    listing = ""

    def close() -> None:
        nonlocal listing
        if listing:
            out.append(f"</{listing}>")
            listing = ""

    while i < len(lines):
        line = lines[i]
        item = re.match(r"\s*(?:([-*])|\d+\.)\s+(.*)", line)
        if line.lstrip().startswith("```"):
            close()
            block = []
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                block.append(lines[i])
                i += 1
            out.append(f"<pre>{html.escape(chr(10).join(block))}</pre>")
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"\|[\s:|-]+$", lines[i + 1]):
            close()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            out.append("<div class=scroll><table><thead><tr>")
            out += [f"<th>{inline(c)}</th>" for c in cells]
            out.append("</tr></thead><tbody>")
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                row = lines[i].strip().strip("|").split("|")
                out.append("<tr>" + "".join(f"<td>{inline(c.strip())}</td>" for c in row) + "</tr>")
                i += 1
            out.append("</tbody></table></div>")
            continue
        elif heading := re.match(r"(#{1,6})\s+(.*)", line):
            close()
            out.append(f"<h4>{inline(heading[2])}</h4>")
        elif item:
            kind = "ul" if item[1] else "ol"
            if listing != kind:
                close()
                out.append(f"<{kind}>")
                listing = kind
            out.append(f"<li>{inline(item[2])}</li>")
        elif line.strip():
            close()
            block = [line.strip().lstrip("> ")]
            while (
                i + 1 < len(lines)
                and re.match(r"[^\s#|`>*-]", lines[i + 1])
                and not re.match(r"\d+\.\s", lines[i + 1])
            ):
                i += 1
                block.append(lines[i].strip())
            out.append(f"<p>{inline(' '.join(block))}</p>")
        i += 1
    close()
    return "".join(out)


def read_notes(patterns: list[str]) -> list[dict]:
    notes = []
    for pattern in patterns:
        for path in sorted(Path().glob(pattern)):
            text = re.sub(r"\A---\n.*?\n---\n", "", path.read_text("utf-8"), flags=re.S).strip()
            title = path.stem
            if match := re.match(r"#\s+(.+)\n?", text):
                title, text = match[1].strip(), text[match.end() :]
            date = re.match(r"\d{4}-\d{2}-\d{2}", path.name)
            notes.append(
                {
                    "title": title,
                    "date": date[0] if date else "",
                    "file": path.as_posix(),
                    "html": markdown(text),
                }
            )
    return notes


# --- What changed ------------------------------------------------------------


def compare_rows(old: list[dict], new: list[dict], place: str, incoming: bool) -> list[dict]:
    """incoming: the client sends these fields, so a new required one breaks it."""
    before, after = {r["name"]: r for r in old}, {r["name"]: r for r in new}
    lines = []
    for name in after.keys() - before.keys():
        row = after[name]
        need = " (required)" if incoming and row["required"] else ""
        lines.append({"text": f"{place}: added {name}, {row['type']}{need}", "breaking": bool(need)})
    for name in before.keys() - after.keys():
        lines.append({"text": f"{place}: removed {name}", "breaking": True})
    for name in before.keys() & after.keys():
        a, b = before[name], after[name]
        if a["type"] != b["type"]:
            lines.append({"text": f"{place}: {name} is now {b['type']}, was {a['type']}", "breaking": True})
        if a["required"] != b["required"]:
            word = "required" if b["required"] else "optional"
            lines.append({"text": f"{place}: {name} is now {word}", "breaking": b["required"] == incoming})
        if a.get("nullable", False) != b.get("nullable", False):
            word = "can now be null" if b["nullable"] else "can no longer be null"
            lines.append({"text": f"{place}: {name} {word}", "breaking": b["nullable"] != incoming})
        if a["rules"] != b["rules"]:
            lines.append({"text": f"{place}: {name} rules are now {b['rules'] or 'none'}", "breaking": False})
    return sorted(lines, key=lambda x: x["text"])


def fields_of(body: dict | None) -> list[dict]:
    return body["fields"] if body else []


def compare(old: dict, new: dict) -> list[dict]:
    changes = []

    def add(kind: str, area: str, name: str, lines: list[dict], breaking: bool = False) -> None:
        breaking = breaking or any(line["breaking"] for line in lines)
        changes.append(
            {
                "kind": kind,
                "area": area,
                "name": name,
                "breaking": breaking,
                "lines": [x["text"] for x in lines],
            }
        )

    before = {e["key"]: e for e in old["endpoints"]}
    after = {e["key"]: e for e in new["endpoints"]}
    for key in sorted(after.keys() - before.keys()):
        add("added", "api", key, [])
    for key in sorted(before.keys() - after.keys()):
        add("removed", "api", key, [], True)
    for key in sorted(before.keys() & after.keys()):
        a, b = before[key], after[key]
        lines = compare_rows(
            [{**p, "name": f"{p['in']} {p['name']}"} for p in a["params"]],
            [{**p, "name": f"{p['in']} {p['name']}"} for p in b["params"]],
            "parameter",
            True,
        )
        lines += compare_rows(fields_of(a["request"]), fields_of(b["request"]), "request", True)
        old_r = {r["status"]: r for r in a["responses"]}
        new_r = {r["status"]: r for r in b["responses"]}
        for status in sorted(new_r.keys() - old_r.keys()):
            lines.append({"text": f"response {status}: added", "breaking": False})
        for status in sorted(old_r.keys() - new_r.keys()):
            lines.append({"text": f"response {status}: removed", "breaking": status.startswith("2")})
        for status in sorted(old_r.keys() & new_r.keys()):
            lines += compare_rows(
                fields_of(old_r[status]["body"]),
                fields_of(new_r[status]["body"]),
                f"response {status}",
                False,
            )
        if a["auth"] != b["auth"]:
            word = "now needs" if b["auth"] else "no longer needs"
            lines.append({"text": f"{word} sign-in", "breaking": b["auth"]})
        if not a["deprecated"] and b["deprecated"]:
            lines.append({"text": "marked as deprecated", "breaking": False})
        if (a["summary"], a["note"]) != (b["summary"], b["note"]):
            lines.append({"text": "description updated", "breaking": False})
        if lines:
            add("changed", "api", key, lines)

    before, after = {t["name"]: t for t in old["tables"]}, {t["name"]: t for t in new["tables"]}
    for name in sorted(after.keys() - before.keys()):
        add("added", "database", name, [])
    for name in sorted(before.keys() - after.keys()):
        add("removed", "database", name, [])
    for name in sorted(before.keys() & after.keys()):
        lines = []
        a = {c["name"]: c for c in before[name]["columns"]}
        b = {c["name"]: c for c in after[name]["columns"]}
        for column in sorted(b.keys() - a.keys()):
            lines.append({"text": f"added {column}, {b[column]['type']}", "breaking": False})
        for column in sorted(a.keys() - b.keys()):
            lines.append({"text": f"removed {column}", "breaking": False})
        for column in sorted(a.keys() & b.keys()):
            for key, label in (("type", "type"), ("nullable", "nullable"), ("references", "references")):
                if a[column][key] != b[column][key]:
                    lines.append(
                        {
                            "text": f"{column}: {label} is now {b[column][key] or 'none'}, was {a[column][key] or 'none'}",
                            "breaking": False,
                        }
                    )
        if before[name]["indexes"] != after[name]["indexes"]:
            lines.append({"text": "indexes updated", "breaking": False})
        if lines:
            add("changed", "database", name, lines)

    for area in ("notes", "guides"):
        a, b = {n["file"]: n for n in old[area]}, {n["file"]: n for n in new[area]}
        for file in sorted(b.keys() - a.keys()):
            add("added", "notes", b[file]["title"], [])
        for file in sorted(a.keys() - b.keys()):
            add("removed", "notes", a[file]["title"], [])
        for file in sorted(a.keys() & b.keys()):
            if a[file] != b[file]:
                add("changed", "notes", b[file]["title"], [])
    return changes


# --- Build -------------------------------------------------------------------


def load(target: str):
    module, _, name = target.partition(":")
    return getattr(importlib.import_module(module), name)


def read_previous(path: str) -> dict:
    try:
        text = Path(path).read_text("utf-8")
    except OSError as exc:
        refuse(f"cannot read the current artifact at {path}: {exc}")
    match = DATA.search(text)
    if not match:
        refuse(
            "the current artifact holds no live-docs data. Check that the link in the config is right "
            "and that its complete source was saved."
        )
    return json.loads(match[1])


def check_git(branch: str) -> None:
    git("fetch", "origin", branch)
    if git("rev-parse", "--is-shallow-repository") == "true":
        git("fetch", "--unshallow", "origin", branch)
    if git("rev-parse", "HEAD") != git("rev-parse", "FETCH_HEAD"):
        refuse(f"HEAD is not the latest origin/{branch}. The artifact is built only from that branch.")
    if git("status", "--porcelain", "--untracked-files=no"):
        refuse("there are uncommitted changes, so the page would not match the shared branch.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="docs/live-docs.json")
    parser.add_argument("--previous", help="saved source of the current artifact")
    parser.add_argument("--first", action="store_true", help="first publish: there is no history yet")
    parser.add_argument("--preview", action="store_true", help="build from any branch. Never publish it")
    parser.add_argument("--out", default=".live-docs/index.html")
    args = parser.parse_args()

    config = json.loads(Path(args.config).read_text("utf-8"))
    branch = config.get("branch", "develop")
    if not args.preview:
        if not (args.previous or args.first):
            refuse("pass --previous with the saved source of the current artifact.")
        check_git(branch)

    # Placeholders replace any real settings, so the import cannot reach a real service
    os.environ.update(config.get("build_env", {}))
    sys.path.insert(0, str(Path.cwd()))
    app = load(config.get("app", "src.main:app"))
    for path in sorted(Path(config.get("models_dir", "src")).rglob("models.py")):
        importlib.import_module(".".join(path.with_suffix("").parts))

    spec = app.openapi()
    content = {
        "endpoints": Spec(spec).endpoints(),
        "tables": read_tables(load(config.get("base", "src.database:Base"))),
        "notes": sorted(
            read_notes(config.get("notes", ["docs/frontend/integrations/*.md"])),
            key=lambda n: (n["date"], n["file"]),
            reverse=True,
        ),
        "guides": read_notes(config.get("guides", ["docs/backend/*.md", "docs/backend/logic/*.md"])),
    }
    digest = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
    commit = git("rev-parse", "HEAD", check=not args.preview)

    history: list[dict] = []
    previous = read_previous(args.previous) if args.previous else None
    if previous and not previous.get("sample"):
        old = previous["commit"]
        history = previous["history"]
        if not args.preview:
            if subprocess.run(["git", "cat-file", "-e", f"{old}^{{commit}}"], capture_output=True).returncode:
                refuse(f"the artifact was built from {old[:8]}, which this repository does not have.")
            if subprocess.run(["git", "merge-base", "--is-ancestor", old, commit]).returncode:
                refuse(f"the artifact already shows a newer or different commit ({old[:8]}).")
        if previous["digest"] == digest:
            print("NO CHANGE: the artifact already matches the code. Do not publish.")
            sys.exit(NO_CHANGE)
        log = git(
            "log", "--no-merges", "--max-count=20", "--format=%an%x09%s", f"{old}..{commit}", check=False
        )
        commits = [line.split("\t", 1) for line in log.splitlines() if "\t" in line]
        entry = {
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "commit": commit,
            "people": sorted({name for name, _ in commits}),
            "commits": [subject for _, subject in commits],
            "changes": compare(previous, content),
        }
        history = [entry, *history][:HISTORY_LIMIT]

    data = {
        "title": config.get("title", spec["info"]["title"]),
        "version": spec["info"].get("version", ""),
        "swagger": config.get("swagger_url", ""),
        "branch": branch,
        "commit": commit,
        "built": datetime.now(UTC).isoformat(timespec="seconds"),
        "preview": args.preview,
        "sample": bool(config.get("sample")),
        "digest": digest,
        "history": history,
        **content,
    }
    template = (Path(__file__).parent.parent / "assets" / "template.html").read_text("utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = template.replace("__TITLE__", html.escape(data["title"])).replace("__DATA__", payload)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, "utf-8")

    print(f"BUILT {out} from {commit[:8] or 'no commit'}")
    print(
        f"{len(content['endpoints'])} endpoints, {len(content['tables'])} tables, {len(content['notes'])} notes"
    )
    if args.preview:
        print("PREVIEW ONLY: do not publish this file.")
    for change in history[0]["changes"] if previous and history else []:
        print(f"- {change['kind']} {change['name']}{' (breaking)' if change['breaking'] else ''}")


if __name__ == "__main__":
    main()
