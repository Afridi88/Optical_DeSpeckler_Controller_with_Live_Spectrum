"""Communication console formatting and text export."""

from pathlib import Path
from time import strftime


def format_entry(message):
    return f"[{strftime('%H:%M:%S')}] {message}\n"


def save_log(filename, text):
    Path(filename).write_text(text, encoding="utf-8")
