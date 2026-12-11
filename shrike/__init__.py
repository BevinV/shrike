"""shrike: find struck-through and underlined words in PDFs, on CPU, and mark them in any parser's Markdown."""
from .apply import mark_elements, mark_html, mark_markdown
from . import words
from .detect import detect, load_model, page_mode
from .integrate import mark, wrap

__version__ = "0.2.0"
__all__ = ["mark", "wrap", "detect", "mark_markdown", "mark_html", "mark_elements", "load_model", "page_mode", "words", "__version__"]
