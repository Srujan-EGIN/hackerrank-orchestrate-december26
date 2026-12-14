"""Local browser workspace. Only explicit static assets and campaign APIs are served."""
import argparse
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from threading import local
from urllib.parse import unquote, urlsplit

from check_keys import local_key
from evidence import DATA, EvidenceStore
from workspace import Workspace, TEMPLATE

WEB = Path(__file__).resolve().parent / "web"
THREAD = local()


def classify(payload):
    from chat_agent import groq_chat
    from typing import Literal
    from pydantic import BaseModel, Field

    class Intent(BaseModel):
        action: Literal["analyze", "plan", "import", "creative", "clarify"]
        search: str = Field(description="Only the stated brand or product, singular, or empty string", max_length=90)

    message = payload.get("message")
    if payload.get("consent") is not True or not isinstance(message, str) or not 0 < len(message.strip()) <= 900:
        raise ValueError("Confirm sharing the question first.")
    try:
        router = groq_chat().with_structured_output(Intent, method="function_calling")
        return router.invoke([("system","Classify this marketing question. No history or a proposed launch means plan. "
                               "Use import for existing reports, creative for inspecting a file. Never invent brands."),
                              ("human",message)]).model_dump()
    except Exception:
        raise ValueError("Could not classify this question. Choose a workflow below.") from None


class Handler(BaseHTTPRequestHandler):
    def send(self, value, content="application/json", status=200):
        data = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
                         "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass

    def allowed(self):
        hosts = {f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")}
        return (self.headers.get("Host") in hosts and
                self.headers.get("Origin", "http://" + self.headers["Host"]) == "http://" + self.headers["Host"])

    def do_GET(self):
        if not self.allowed():
            return self.send({}, status=403)
        path = unquote(urlsplit(self.path).path)
        if path == "/api/examples":
            from demo import examples
            store = EvidenceStore()
            try:
                return self.send(examples(store, self.server.catalog))
            except (OSError, ValueError, KeyError):
                return self.send(dict(error="Scored examples unavailable. Check the saved run."), status=503)
            finally:
                store.close()
        if path in ("/evaluation.md", "/output.csv"):
            file = WEB.parent / "evaluation/evaluation.md" if path == "/evaluation.md" else WEB.parent.parent / "output.csv"
            if not file.is_file():
                return self.send({}, status=404)
            return self.send(file.read_bytes(), "text/plain; charset=utf-8" if path.endswith("md") else "text/csv; charset=utf-8")
        if path == "/api/catalog":
            return self.send(dict(cases=list(self.server.catalog.values()), groq=bool(local_key("GROQ_API_KEY"))))
        if path == "/template.csv":
            return self.send(TEMPLATE.encode(), "text/csv; charset=utf-8")
        if path in ("/", "/app.js", "/style.css"):
            file = WEB / ("index.html" if path == "/" else path[1:])
            return self.send(file.read_bytes(), mimetypes.guess_type(file.name)[0] + "; charset=utf-8")
        if path.startswith("/media/") and path[1:] in self.server.images:
            image = (DATA / path[1:]).resolve()
            if image.is_relative_to(DATA / "media") and image.is_file():
                return self.send(image.read_bytes(), "image/jpeg")
        self.send({}, status=404)

    def do_POST(self):
        if not self.allowed() or self.path not in ("/api/ask", "/api/vision", "/api/intent", "/api/audit", "/api/campaign", "/api/import", "/api/budget", "/api/report") or self.headers.get_content_type() != "application/json":
            return self.send({}, status=403)
        if self.path != "/api/ask":
            from vision import inspect_frames
            from workspace_views import audit_saved, campaign_detail, import_columns, validate_import
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 2400000:
                    raise ValueError("Reduce the size of the creative.")
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict):
                    raise ValueError("Expected a request object.")
                if self.path == "/api/report":
                    from report_pdf import render_pdf
                    return self.send(render_pdf(payload), "application/pdf")
                if self.path == "/api/import":
                    result = (import_columns(payload["csv"]) if "csv" in payload
                              else validate_import(payload.get("upload"), payload.get("mapping")))
                elif self.path in ("/api/audit", "/api/campaign", "/api/budget"):
                    if not hasattr(THREAD, "workspace"):
                        THREAD.workspace = Workspace(EvidenceStore())
                    workspace = THREAD.workspace
                    if self.path == "/api/audit":
                        result = audit_saved(workspace.store, payload.get("keys"))
                    elif self.path == "/api/campaign":
                        result = campaign_detail(workspace, payload.get("id"))
                    else:
                        result = workspace.ask(dict(payload, budget_preview=True, message="Preview scenario budget"))
                else:
                    result = (inspect_frames if self.path == "/api/vision" else classify)(payload)
                return self.send(result)
            except (ValueError, csv.Error) as exc:
                return self.send(dict(error=str(exc)), status=400)
            except (OSError, KeyError, IndexError):
                return self.send(dict(error="The required saved evidence is unavailable."), status=503)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def emit(event):
            self.wfile.write((json.dumps(event, allow_nan=False) + "\n").encode())
            self.wfile.flush()

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 350000:
                return emit(dict(type="error", error="Keep your request under 350 KB."))
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a request object.")
            if not hasattr(THREAD, "workspace"):
                THREAD.workspace = Workspace(EvidenceStore())
            result = THREAD.workspace.ask(body, emit)
            emit(dict(type="answer", result=result))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except (csv.Error, json.JSONDecodeError, UnicodeError):
            emit(dict(type="error", error="Check the CSV formatting and UTF-8 encoding."))
        except ValueError as exc:
            emit(dict(type="error", error=str(exc)))
        except Exception:
            emit(dict(type="error", error="The investigation stopped before a verified answer. Try again."))


def server(port=8765):
    from concurrent.futures import ThreadPoolExecutor

    class LocalServer(ThreadingHTTPServer):
        pool = ThreadPoolExecutor(max_workers=4)

        def process_request(self, request, client_address):
            request.settimeout(50)
            self.pool.submit(self.process_request_thread, request, client_address)

        def server_close(self):
            super().server_close()
            self.pool.shutdown()

    app = LocalServer(("127.0.0.1", port), Handler)
    store = EvidenceStore()
    app.catalog = Workspace(store).cases
    app.images = {path for r in store._rows("SELECT media_path FROM ads") for path in
                  (r["media_path"] or "").splitlines() if path.lower().endswith(".jpg")}
    store.close()
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8765, type=int)
    with server(parser.parse_args().port) as app:
        print(f"Campaign workspace at http://127.0.0.1:{app.server_port}", flush=True)
        app.serve_forever()
