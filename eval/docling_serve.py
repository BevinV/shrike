"""Local stand-in for parse-bench's docling_parse endpoint: POST {"inputs": {"pdf_base64": ...}} ->
{"markdown": ..., "pages": [{"page": n, "markdown": ...}]}. Docling's default PDF pipeline, CPU. One request at a
time per process (the converter is shared); run several on different ports behind parse-bench's concurrency."""
import base64, json, os, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from docling.document_converter import DocumentConverter

conv = DocumentConverter()
lock = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        pdf = base64.b64decode(body["inputs"]["pdf_base64"])
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(pdf); f.flush()
            try:
                with lock:
                    doc = conv.convert(f.name).document
                pages = [{"page": p, "markdown": doc.export_to_markdown(page_no=p, traverse_pictures=True)} for p in sorted(doc.pages)]
                out = {"markdown": doc.export_to_markdown(traverse_pictures=True), "pages": pages}
                code = 200
            except Exception as e:  # noqa: BLE001
                out, code = {"error": str(e)}, 500
        data = json.dumps(out).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
