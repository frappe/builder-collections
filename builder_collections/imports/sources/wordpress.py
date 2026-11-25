"""A WordPress export (Tools, then Export, in WordPress): a WXR file. Its posts come with their author,
categories, tags and featured image. Pages, attachments and posts in the trash are left out."""

import re
from collections.abc import Iterator

import frappe
from bs4 import BeautifulSoup, Tag
from frappe import _

from builder_collections.imports.records import ImportedRecord, get_blog_columns
from builder_collections.imports.sources.base import Source, parse_date, read_uploaded_file

POST_STATUSES = ("publish", "future", "draft", "pending", "private")
BLOCK_RE = re.compile(r"<(p|div|h[1-6]|ul|ol|figure|blockquote|table|pre)\b", re.IGNORECASE)


class WordPressExport(Source):
	def __init__(self, content: bytes):
		super().__init__()
		self.channel = BeautifulSoup(content, "xml").find("channel")
		if not self.channel or not self.channel.find("wp:wxr_version"):
			frappe.throw(_("The file is not a WordPress export."))
		self.authors = {
			text(author, "wp:author_login"): text(author, "wp:author_display_name")
			for author in self.channel.find_all("wp:author")
		}
		self.attachments = {
			text(item, "wp:post_id"): text(item, "wp:attachment_url")
			for item in self.channel.find_all("item")
			if text(item, "wp:post_type") == "attachment"
		}

	@classmethod
	def from_config(cls, config: dict) -> "WordPressExport":
		return cls(read_uploaded_file(config.get("file_url")))

	@property
	def columns(self):
		return get_blog_columns(
			"body", "excerpt", "cover_image", "published_on", "author", "categories", "tags"
		)

	def get_records(self) -> Iterator[ImportedRecord]:
		for item in self.channel.find_all("item"):
			if text(item, "wp:post_type") == "post" and text(item, "wp:status") in POST_STATUSES:
				yield self.to_record(item)

	def to_record(self, item: Tag) -> ImportedRecord:
		login = text(item, "dc:creator")
		values = {
			"body": add_paragraphs(text(item, "content:encoded")),
			"excerpt": text(item, "excerpt:encoded"),
			"cover_image": self.attachments.get(get_meta(item, "_thumbnail_id")),
			# a draft's GMT date is all zeros
			"published_on": parse_date(text(item, "wp:post_date_gmt"))
			or parse_date(text(item, "wp:post_date")),
			"author": self.authors.get(login) or login,
			"categories": get_terms(item, "category"),
			"tags": get_terms(item, "post_tag"),
		}
		return ImportedRecord(
			title=text(item, "title") or _("Untitled"),
			values=values,
			slug=text(item, "wp:post_name") or None,
			source_url=text(item, "link"),
		)


def text(element: Tag, name: str) -> str:
	found = element.find(name)
	return found.get_text().strip() if found else ""


def get_meta(item: Tag, key: str) -> str | None:
	for meta in item.find_all("wp:postmeta"):
		if text(meta, "wp:meta_key") == key:
			return text(meta, "wp:meta_value")
	return None


def get_terms(item: Tag, domain: str) -> list[str]:
	return [category.get_text().strip() for category in item.find_all("category", domain=domain)]


def add_paragraphs(html: str) -> str:
	"""WordPress keeps a post of its classic editor without <p>, and adds them as it shows the post."""
	if not html or BLOCK_RE.search(html):
		return html
	parts = (part.strip() for part in re.split(r"\n\s*\n", html))
	return "".join(f"<p>{part.replace(chr(10), '<br>')}</p>" for part in parts if part)
