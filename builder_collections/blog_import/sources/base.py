"""What every source gives the importer, and the one way sources read the web."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse

import frappe
from builder.public_fetch import public_session
from dateutil import parser as date_parser
from frappe import _

from builder_collections.collections.schema import slugify

USER_AGENT = "Mozilla/5.0 (compatible; FrappeBuilderCollections/1.0)"
TIMEOUT = 15
MAX_PAGE_BYTES = 2_000_000
# "/posts/hello/index.html" and "/hello.html" both give "hello"
PAGE_SUFFIX_RE = re.compile(r"(/index)?\.html?$")


@dataclass
class ImportedPost:
	title: str
	source_url: str
	body: str = ""
	cover_image: str | None = None
	published_on: datetime | None = None

	@property
	def slug(self) -> str:
		"""The last part of the post's own URL, so the entry keeps the address readers know."""
		path = PAGE_SUFFIX_RE.sub("", urlparse(self.source_url).path.rstrip("/"))
		return slugify(path.rsplit("/", 1)[-1] or self.title)


class Source:
	"""Gives posts one at a time. A post it cannot read goes to `failures`, and the others still come."""

	def __init__(self):
		self.failures: list[str] = []

	def get_posts(self) -> Iterator[ImportedPost]:
		raise NotImplementedError


@dataclass
class FetchedFile:
	content: bytes
	url: str
	content_type: str


def fetch(url: str, max_bytes: int = MAX_PAGE_BYTES) -> FetchedFile:
	"""GET through Builder's public_session, which refuses private addresses on every redirect."""
	response = public_session().get(url, timeout=TIMEOUT, stream=True, headers={"User-Agent": USER_AGENT})
	try:
		if response.status_code >= 400:
			frappe.throw(_("{0} answered HTTP {1}.").format(url, response.status_code))
		chunks, size = [], 0
		for chunk in response.iter_content(chunk_size=65536):
			size += len(chunk)
			if size > max_bytes:
				frappe.throw(_("{0} is larger than {1} bytes.").format(url, max_bytes))
			chunks.append(chunk)
	finally:
		response.close()
	content_type = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
	return FetchedFile(b"".join(chunks), response.url, content_type)


def parse_date(text: str | None) -> datetime | None:
	if not text:
		return None
	try:
		return date_parser.parse(text, fuzzy=True)
	except ValueError, OverflowError:
		return None
