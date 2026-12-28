"""Show a chapbook in the browser, and update it as its files change."""

import io
import json
import logging
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

import pypdfium2

from volksbuch.errors import VolksbuchError
from volksbuch.paper import Paper
from volksbuch.render import render
from volksbuch.source import SourceFormat, read_source

POLL_SECONDS = 0.2
IMAGE_SCALE = 2.5  # 180 dpi

# The libraries whose warnings are about the user's files
LOGGERS = ["asciidocr", "weasyprint"]


class Preview:
    """The latest rendering of a book, shared between threads."""

    def __init__(
        self,
        source: Path,
        source_format: SourceFormat,
        css: list[Path],
        default_css: bool,
        make_cover: bool,
        paper: Paper,
        base_dir: Path,
    ):
        self.source = source
        self.source_format = source_format
        self.included_files: list[Path] = []
        self.css = css
        self.default_css = default_css
        self.make_cover = make_cover
        self.paper = paper
        self.base_dir = base_dir
        self.changed = threading.Condition()
        # From the clock, so that a page left open notices a restart
        self.version = time.time_ns() // 1_000_000
        self.messages: list[str] = []
        self._pdf: pypdfium2.PdfDocument | None = None
        self._pdf_lock = threading.Lock()  # PDFium is not thread-safe

    def update(self) -> None:
        """Render the book. If that fails, keep the last good pages."""
        pdf = None
        with _Warnings() as warnings:
            try:
                document = read_source(
                    self.source.read_bytes(), self.source_format, self.base_dir
                )
                self.included_files = document.included_files
                book = render(
                    document.html,
                    self.base_dir,
                    self.css,
                    default_css=self.default_css,
                    make_cover=self.make_cover,
                    paper=self.paper,
                )
                with self._pdf_lock:
                    pdf = pypdfium2.PdfDocument(book.pdf())
                messages = warnings.messages
            except (VolksbuchError, OSError) as error:
                messages = [f"Error: {error}"]
            except Exception as error:  # WeasyPrint can fail on odd CSS
                messages = [f"Error: {type(error).__name__}: {error}"]
        with self.changed:
            if pdf is not None:
                with self._pdf_lock:
                    old, self._pdf = self._pdf, pdf
                    if old is not None:
                        old.close()
            self.messages = messages
            self.version += 1
            self.changed.notify_all()

    def watch(self) -> None:
        """Update whenever a file changes, forever."""
        seen = self._stamps()
        self.update()
        while True:
            time.sleep(POLL_SECONDS)
            now = self._stamps()
            # Files that were not watched before, such as includes, are not news
            if all(
                seen.get(path, stamp) == stamp for path, stamp in now.items()
            ):
                seen = now
                continue
            # Wait for the editor to finish saving
            while True:
                time.sleep(POLL_SECONDS / 2)
                later = self._stamps()
                if later == now:
                    break
                now = later
            seen = now
            self.update()

    def state(self) -> dict:
        with self.changed:
            with self._pdf_lock:
                pages = len(self._pdf) if self._pdf else 0
                size = self._pdf[0].get_size() if self._pdf else (1, 1)
            return {
                "version": self.version,
                "pages": pages,
                "shape": size[0] / size[1],
                "messages": self.messages,
            }

    def page_image(self, number: int) -> bytes | None:
        """Return a page as a PNG, counting from 1."""
        with self._pdf_lock:
            if self._pdf is None or not 1 <= number <= len(self._pdf):
                return None
            page = self._pdf[number - 1]
            image = page.render(scale=IMAGE_SCALE).to_pil()
        buffer = io.BytesIO()
        image.save(buffer, "PNG", compress_level=1)
        return buffer.getvalue()

    def _stamps(self) -> dict[Path, tuple[int, int] | None]:
        files = (
            self.source,
            *self.included_files,
            *self.css,
            *self.paper.default_styles,
        )
        return {path: _stamp(path) for path in files}


def serve(
    source: Path,
    source_format: SourceFormat,
    css: list[Path],
    default_css: bool,
    make_cover: bool,
    paper: Paper,
    base_dir: Path,
    port: int,
    open_browser: bool,
) -> None:
    """Serve a preview to this computer only, until interrupted."""
    preview = Preview(
        source, source_format, css, default_css, make_cover, paper, base_dir
    )

    class Handler(_Handler):
        pass

    Handler.preview = preview
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Previewing {source} at {url}", file=sys.stderr)
        print("Press Ctrl-C to stop.", file=sys.stderr, flush=True)
        threading.Thread(target=preview.watch, daemon=True).start()
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


class _Handler(BaseHTTPRequestHandler):
    preview: Preview

    def do_GET(self) -> None:
        path = self.path.partition("?")[0]
        try:
            if path == "/":
                page = resources.files("volksbuch") / "preview.html"
                self._send("text/html; charset=utf-8", page.read_bytes())
            elif path == "/events":
                self._send_events()
            elif path.startswith("/pages/") and path[7:].isdecimal():
                image = self.preview.page_image(int(path[7:]))
                if image is None:
                    self.send_error(404)
                else:
                    self._send("image/png", image)
            else:
                self.send_error(404)
        except ConnectionError:
            pass  # the browser moved on

    def _send(self, content_type: str, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_events(self) -> None:
        """Send the state now, and again each time it changes."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        sent = None
        while True:
            state = self.preview.state()
            if state["version"] != sent:
                self.wfile.write(f"data: {json.dumps(state)}\n\n".encode())
                sent = state["version"]
            else:
                self.wfile.write(b": still here\n\n")
            with self.preview.changed:
                self.preview.changed.wait_for(
                    lambda sent=sent: self.preview.version != sent, timeout=15
                )

    def log_message(self, *args) -> None:
        pass


class _Warnings(logging.Handler):
    """Collect warnings, such as CSS that WeasyPrint doesn't understand."""

    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(f"{record.levelname}: {record.getMessage()}")

    def __enter__(self):
        for name in LOGGERS:
            logging.getLogger(name).addHandler(self)
        return self

    def __exit__(self, *exc) -> None:
        for name in LOGGERS:
            logging.getLogger(name).removeHandler(self)


def _stamp(path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size
