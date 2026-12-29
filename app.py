"""Embeddable Ham Fact of the Day widget, implemented as a WSGI app."""
import datetime as dt
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
from urllib.parse import parse_qs, urlsplit

import stats_dashboard
from scripts import stats_store

try:
    import dashboard_auth_v1 as dashboard_auth
except Exception:
    dashboard_auth = None

ROOT = Path(__file__).resolve().parent
FACTS_PATH = ROOT / "data" / "facts.json"
IMAGE_NAME = re.compile(r"^[\w.-]+\.(?:png|jpe?g|gif|webp)$", re.I)


def record_fact(fact):
    """Append a compact record of a fact served, using UTC monthly files."""
    now = dt.datetime.now(dt.timezone.utc)
    event = {"v": 1, "at": now.isoformat(timespec="seconds"),
             "c": fact["category"], "id": fact["id"]}
    directory = Path(os.environ.get("FOTD_STATS_DIR", str(ROOT / "stats")))
    stats_store.append(directory, event)


def image_for(item):
    """Return a safe, present catalog image filename, or no image."""
    name = item.get("image", "")
    if not isinstance(name, str) or not name or Path(name).name != name:
        return None
    if not IMAGE_NAME.fullmatch(name) or not (FACTS_PATH.parent / "images" / name).is_file():
        return None
    return name


def reference_for(item):
    ref = item.get("ref")
    if not isinstance(ref, dict):
        return None
    address = ref.get("url")
    if not isinstance(address, str) or not address or any(c.isspace() or ord(c) < 32 for c in address):
        return None
    try:
        url = urlsplit(address)
        if url.scheme.lower() in ("http", "https") and url.hostname and "\\" not in address:
            title = ref.get("title")
            return {"url": address, "title": title if isinstance(title, str) and title.strip() else None}
    except ValueError:
        pass
    return None


def facts():
    """Return validated facts from the editable catalog."""
    with FACTS_PATH.open(encoding="utf-8") as source:
        catalog = json.load(source)
    if not isinstance(catalog, dict) or not isinstance(catalog.get("vetted"), dict) or not isinstance(catalog["vetted"].get("category"), dict):
        raise ValueError("The fact catalog must contain vetted category groups.")
    valid = []
    for category, items in catalog["vetted"]["category"].items():
        if not isinstance(category, str) or not category.strip() or not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            if not all(isinstance(item.get(key), str) and item[key].strip()
                       for key in ("id", "fact")):
                continue
            detail = item.get("detail", "")
            if not isinstance(detail, str):
                continue
            valid.append({"id": item["id"], "category": category,
                          "fact": item["fact"], "detail": detail,
                          "image": image_for(item), "ref": reference_for(item)})
    if not valid:
        raise ValueError("No usable facts are available.")
    return valid


def categories(catalog=None):
    catalog = catalog if catalog is not None else facts()
    return list(dict.fromkeys(item["category"] for item in catalog))


def choose_fact(category=None, previous=None, image_only=False, previous_category=None):
    catalog = facts()
    available_categories = categories(catalog)
    if category is not None and category not in available_categories:
        raise ValueError("Invalid category.")
    choices = [item for item in catalog if category is None or item["category"] == category]
    if image_only:
        choices = [item for item in choices if item["image"]]
    if not choices:
        qualifier = " image-enabled" if image_only else ""
        raise ValueError(f"No usable{qualifier} facts are available.")
    alternatives = [item for item in choices if not (item["id"] == previous and
                    (category is not None or previous_category is None or item["category"] == previous_category))]
    return secrets.choice(alternatives or choices)


def dashboard_authorization(environ):
    unavailable = ("503 Service Unavailable", [("Cache-Control", "no-store")],
                   b"Dashboard authentication is unavailable.\n")
    try:
        if dashboard_auth is None:
            return unavailable
        password_file = os.environ.get("DASHBOARD_PASSWORD_FILE")
        if password_file is None:
            password_file = str(Path.home() / ".dashboard_password")
        elif not password_file or not Path(password_file).is_absolute():
            return unavailable
        return dashboard_auth.check(environ, password_file)
    except Exception:
        return unavailable


def application(environ, start_response):
    path = environ.get("PATH_INFO", "/")
    if path == "" and environ.get("SCRIPT_NAME"):
        location = environ["SCRIPT_NAME"] + "/"
        if environ.get("QUERY_STRING"):
            location += "?" + environ["QUERY_STRING"]
        start_response("302 Found", [("Location", location), ("Cache-Control", "no-store"), ("Content-Length", "0")])
        return [b""]
    query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    status, content_type = "200 OK", "text/html; charset=utf-8"
    headers = [("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")]
    try:
        if path in ("", "/"):
            if query.get("view", [""])[0] == "stats":
                # Use the same parsed query decision as dashboard dispatch.
                denial = dashboard_authorization(environ)
                if denial is not None:
                    denial_status, denial_headers, denial_body = denial
                    protected_headers = [(key, value) for key, value in denial_headers
                                         if key.lower() not in ("cache-control", "content-length", "content-type")]
                    protected_headers += [("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                                          ("Content-Type", "text/plain; charset=utf-8"),
                                          ("Content-Length", str(len(denial_body)))]
                    start_response(denial_status, protected_headers)
                    return [denial_body]
                directory = Path(os.environ.get("FOTD_STATS_DIR", str(ROOT / "stats")))
                section = query.get("section", [None])[0]
                catalog = facts() if section == "facts" else None
                body = stats_dashboard.render(directory, catalog, query.get("period", ["all"])[0], section=section)
            else:
                body = (ROOT / "templates" / "index.html").read_bytes()
        elif path == "/image-view":
            body = (ROOT / "templates" / "image-view.html").read_bytes()
        elif path == "/api/categories":
            content_type = "application/json; charset=utf-8"
            image_only = query.get("imageonly", ["false"])[0].lower()
            if image_only not in ("true", "false"):
                raise ValueError("Invalid imageonly parameter.")
            catalog = facts()
            if image_only == "true":
                catalog = [item for item in catalog if item["image"]]
            body = json.dumps({"categories": categories(catalog)}).encode()
        elif path == "/api/fact":
            content_type = "application/json; charset=utf-8"
            category = query.get("category", [None])[0] or None
            image_only = query.get("imageonly", ["false"])[0].lower()
            if image_only not in ("true", "false"):
                raise ValueError("Invalid imageonly parameter.")
            fact = choose_fact(category, query.get("previous", [None])[0], image_only == "true", query.get("previous_category", [None])[0])
            body = json.dumps(fact).encode()
            try:
                record_fact(fact)
            except (OSError, ValueError) as exc:
                errors = environ.get("wsgi.errors")
                if errors is not None:
                    print(f"Unable to record fact statistics: {exc}", file=errors)
        elif path.startswith("/images/"):
            name = path.removeprefix("/images/")
            if "/" in name or not IMAGE_NAME.fullmatch(name):
                raise FileNotFoundError
            image_path = FACTS_PATH.parent / "images" / name
            if not image_path.is_file():
                raise FileNotFoundError
            body = image_path.read_bytes()
            content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        elif path in ("/static/app.js", "/static/style.css", "/static/image-view.js"):
            body = (ROOT / path.lstrip("/")).read_bytes()
            content_type = "text/javascript; charset=utf-8" if path.endswith(".js") else "text/css; charset=utf-8"
        else:
            raise FileNotFoundError
    except ValueError as exc:
        status, content_type = "400 Bad Request", "application/json; charset=utf-8"
        body = json.dumps({"error": str(exc)}).encode()
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        status, content_type = "404 Not Found", "text/plain; charset=utf-8"
        body = b"Resource unavailable."
    headers += [("Content-Type", content_type), ("Content-Length", str(len(body)))]
    start_response(status, headers)
    return [body]


if __name__ == "__main__":
    from wsgiref.simple_server import make_server
    port = int(os.environ.get("PORT", "8001"))
    with make_server("127.0.0.1", port, application) as server:
        print(f"Ham Fact of the Day running at http://127.0.0.1:{port}/", flush=True)
        server.serve_forever()
