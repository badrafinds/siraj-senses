"""Document-reading sense: local files -> Markdown via MarkItDown.

Audit gates (docs/AUDIT.md, 2026-12-26) — upstream can reach the
network, we never let it:
- local files only: URLs/data URIs refused (no SSRF, no fetching);
  convert_local(), never convert()/convert_uri().
- no llm_client / docintel_endpoint / cu_endpoint is ever passed, so
  Azure Document Intelligence, Content Understanding and LLM image
  captioning stay off; the [documents] extra excludes those packages.
- audio/video/image extensions refused: upstream audio transcription
  sends audio to Google's speech API, and images are senses_look's job.
- plugins explicitly disabled; exiftool subprocess disabled
  (exiftool_path=""), so conversion spawns no processes.
- size cap before conversion; missing package = install hint, never
  fabricated Markdown.
"""
import os
from urllib.parse import urlparse

from . import InstallHint, load
from ..events import SenseEvent, Modality

ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".csv", ".tsv",
    ".html", ".htm", ".txt", ".md", ".markdown", ".json", ".xml",
    ".epub", ".msg", ".ipynb", ".rtf", ".rss", ".atom",
}
DEFAULT_MAX_BYTES = 25 * 1024 * 1024      # 25 MiB input cap
MAX_MARKDOWN_CHARS = 2_000_000            # output cap, flagged if hit
INSTALL_HINT = "pip install 'markitdown[pdf,docx,pptx,xlsx]'"


class DocumentRefused(ValueError):
    """Gate refusal: the file was not read, on purpose."""


def _check_local_file(path, max_bytes):
    if not isinstance(path, str) or not path.strip():
        raise DocumentRefused("document_path must be a non-empty local path")
    scheme = urlparse(path.strip()).scheme.lower()
    if scheme in ("http", "https", "ftp", "data", "file"):
        raise DocumentRefused(
            f"refusing {scheme}: source — local files only, no fetching")
    ext = os.path.splitext(path)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentRefused(
            f"refusing extension {ext or '(none)'!r}: document formats "
            f"only {sorted(ALLOWED_EXTENSIONS)} (audio would be sent to "
            "a cloud speech API upstream; images belong to senses_look)")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"no such document: {path}")
    size = os.path.getsize(path)
    if size > max_bytes:
        raise DocumentRefused(
            f"document is {size} bytes, over the {max_bytes}-byte cap")
    return size


class MarkItDownReader:
    """Lazy MarkItDown wrapper; heavy deps load only when reading."""

    def __init__(self, converter_factory=None):
        # converter_factory is a test seam; production builds the real
        # MarkItDown with every network/cloud option left unset.
        self._factory = converter_factory
        self._converter = None

    def _get(self):
        if self._converter is None:
            if self._factory is not None:
                self._converter = self._factory()
            else:
                module = load("markitdown", INSTALL_HINT)
                self._converter = module.MarkItDown(
                    enable_plugins=False,   # no entry-point code loading
                    exiftool_path="",       # no subprocess metadata reader
                    # llm_client / docintel_endpoint / cu_endpoint are
                    # deliberately never passed: cloud stays off.
                )
        return self._converter

    def read(self, path, max_bytes=DEFAULT_MAX_BYTES):
        size = _check_local_file(path, max_bytes)
        result = self._get().convert_local(path)
        markdown = getattr(result, "markdown", None)
        if markdown is None:
            markdown = getattr(result, "text_content", "")
        truncated = len(markdown) > MAX_MARKDOWN_CHARS
        if truncated:
            markdown = markdown[:MAX_MARKDOWN_CHARS]
        title = getattr(result, "title", None)
        event = SenseEvent(
            Modality.TEXT, "document", 1.0, text=markdown[:2000],
            source="markitdown",
            meta={"path": path, "bytes": size, "chars": len(markdown),
                  "title": title, "truncated": truncated})
        return {"markdown": markdown, "title": title,
                "chars": len(markdown), "bytes": size, "path": path,
                "truncated": truncated,
                "engine": "markitdown (local only)",
                "event": event.to_dict()}
