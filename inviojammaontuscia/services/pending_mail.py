"""Persist articles awaiting successful email delivery for each news source."""

import hashlib
import json
import os
import tempfile
import threading
from pathlib import Path


class PendingMail:
    """Keep discovered URLs and any generated article until SMTP accepts it."""

    _locks = {}
    _locks_guard = threading.Lock()

    def __init__(self, data_folder, website):
        identifier = hashlib.sha256(website.encode("utf-8")).hexdigest()
        self.path = Path(data_folder) / "pending_mail" / f"{identifier}.json"
        with self._locks_guard:
            self.lock = self._locks.setdefault(self.path.resolve(), threading.Lock())
        self.articles = {}

    def load(self):
        self.articles = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def add(self, urls):
        before = len(self.articles)
        for url in urls:
            if "rss" not in url:
                self.articles.setdefault(url, None)
        if len(self.articles) != before:
            self.save()

    def remember(self, url, article):
        self.articles[url] = article
        self.save()

    def complete(self, url):
        del self.articles[url]
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as file:
                temporary_path = Path(file.name)
                json.dump(self.articles, file, ensure_ascii=False)
            os.replace(temporary_path, self.path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
