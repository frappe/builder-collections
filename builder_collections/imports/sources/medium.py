"""A Medium export (Medium's Settings, then Download your information): a ZIP with one HTML file per post.

Drafts are left out. Medium also keeps each response you wrote as a post, so responses come too."""

import io
import zipfile
from collections.abc import Iterator

import frappe
from bs4 import BeautifulSoup
from frappe import _

from builder_collections.imports.records import ImportedRecord, get_blog_columns
from builder_collections.imports.sources.base import Source, parse_date, read_uploaded_file, take_cover_image

MAX_POSTS = 5000
MAX_POST_BYTES = 5_000_000


class MediumExport(Source):
	def __init__(self, content: bytes):
		super().__init__()
		try:
			self.archive = zipfile.ZipFile(io.BytesIO(content))
		except zipfile.BadZipFile:
			frappe.throw(_("The file is not a ZIP file."))
		self.posts = sorted(
			(info for info in self.archive.infolist() if is_published_post(info.filename)),
			key=lambda info: info.filename,
		)
		if not self.posts:
			frappe.throw(_("The ZIP has no posts. Upload the export from Medium."))
		if len(self.posts) > MAX_POSTS:
			frappe.throw(_("Import up to {0} posts at a time.").format(MAX_POSTS))

	@classmethod
	def from_config(cls, config: dict) -> "MediumExport":
		return cls(read_uploaded_file(config.get("file_url")))

	@property
	def columns(self):
		return get_blog_columns("body", "excerpt", "cover_image", "published_on", "author")

	def get_records(self) -> Iterator[ImportedRecord]:
		for info in self.posts:
			if info.file_size > MAX_POST_BYTES:
				self.failures.append(_("{0} is too large. Skipped.").format(info.filename))
				continue
			if record := self.to_record(BeautifulSoup(self.archive.read(info), "lxml"), info.filename):
				yield record

	def to_record(self, soup: BeautifulSoup, filename: str) -> ImportedRecord | None:
		title, body = soup.select_one("h1.p-name"), soup.select_one("section[data-field='body']")
		if not title or not body:
			self.failures.append(_("{0} has no title or body. Skipped.").format(filename))
			return None
		# the body starts with the title and the subtitle again
		for repeated in body.select(".graf--title, .graf--subtitle"):
			repeated.decompose()
		cover, html = take_cover_image(body.decode_contents())
		subtitle = soup.select_one("section[data-field='subtitle']")
		published, author = soup.select_one("time.dt-published"), soup.select_one("a.p-author")
		canonical = soup.select_one("a.p-canonical")
		values = {
			"body": html,
			"excerpt": subtitle and subtitle.get_text(" ", strip=True),
			"cover_image": cover,
			"published_on": parse_date(published and published.get("datetime")),
			"author": author and author.get_text(strip=True),
		}
		return ImportedRecord(
			title=title.get_text(" ", strip=True),
			values=values,
			source_url=canonical and canonical.get("href"),
		)


def is_published_post(filename: str) -> bool:
	folder, _slash, name = filename.rpartition("/")
	return folder.endswith("posts") and name.endswith(".html") and not name.startswith("draft_")
