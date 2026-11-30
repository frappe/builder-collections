"""RSS 2.0 and Atom feeds. Medium, Substack, Ghost, WordPress and most static site generators publish one."""

import time
from collections.abc import Iterator
from urllib.parse import urljoin

import frappe
import soupsieve
from bs4 import BeautifulSoup, Tag
from frappe import _

from builder_collections.imports.records import ImportedRecord, get_blog_columns
from builder_collections.imports.sources.base import Source, fetch, parse_date, take_cover_image

FULL_TAGS = ("content:encoded", "content")
SUMMARY_TAGS = ("description", "summary")
DATE_TAGS = ("pubDate", "published", "dc:date", "updated")


class FeedSource(Source):
	"""A feed that gives only summaries names `body`, a selector of the post on each post's page. The import
	then reads each post there, and the feed's summary is the excerpt."""

	# seconds between two post pages, so an import does not load the blog's server
	request_delay = 1.0

	def __init__(self, url: str, body: str | None = None):
		super().__init__()
		self.url, self.body = url, body
		self.has_full_posts = False
		self.has_read_page = False
		# a check reads every item from the feed alone, and pages only for its samples
		self.reads_pages = bool(body)

	@classmethod
	def from_config(cls, config: dict) -> "FeedSource":
		if not config.get("url"):
			frappe.throw(_("A feed source needs its url."))
		try:
			soupsieve.compile(config.get("body") or "body")
		except soupsieve.SelectorSyntaxError:
			frappe.throw(_("{0} is not a valid CSS selector.").format(config["body"]))
		return cls(config["url"], config.get("body") or None)

	@property
	def columns(self):
		return get_blog_columns("body", "excerpt", "cover_image", "published_on", "author", "tags")

	def get_records(self) -> Iterator[ImportedRecord]:
		file = fetch(self.url)
		soup = BeautifulSoup(file.content, "xml")
		if not soup.find(["rss", "feed", "RDF"]):
			frappe.throw(_("{0} is not an RSS or Atom feed.").format(self.url))
		for item in soup.find_all(["item", "entry"]):
			if record := self.to_record(item, file.url):
				yield record

	def to_record(self, item: Tag, base_url: str) -> ImportedRecord | None:
		link = item.find("link", rel="alternate") or item.find("link")
		url = link and (link.get("href") or link.get_text(strip=True))
		title = item.find("title")
		if not url or not title:
			self.failures.append(_("A feed item has no link or title. Skipped."))
			return None
		post_url = urljoin(base_url, url)
		full, summary = get_html(item, FULL_TAGS), get_html(item, SUMMARY_TAGS)
		self.has_full_posts = self.has_full_posts or bool(full)
		body, cover = full or summary, get_cover_image(item)
		if self.body and self.reads_pages and (body := self.read_post(post_url)) is None:
			return None
		if not cover:
			# Medium and many others name no cover, and lead the post with its image
			cover, body = take_cover_image(body)
		values = {
			"body": body,
			# a summary is an excerpt only next to the full post
			"excerpt": BeautifulSoup(summary, "html.parser").get_text(" ", strip=True)
			if (full or self.body) and summary
			else "",
			"cover_image": cover,
			"published_on": parse_date(first_text(item, DATE_TAGS)),
			"author": get_author(item),
			"tags": [tag.get("term") or tag.get_text(strip=True) for tag in item.find_all("category")],
		}
		return ImportedRecord(title=title.get_text(strip=True), values=values, source_url=post_url)

	def read_post(self, url: str) -> str | None:
		"""The post's HTML from its page. A page with no post text there, such as a post on another site, is
		a failure, so the import makes no entry of the summary alone."""
		if self.has_read_page:
			time.sleep(self.request_delay)
		self.has_read_page = True
		try:
			page = BeautifulSoup(fetch(url).content, "lxml")
		except frappe.ValidationError as error:
			frappe.clear_last_message()
			self.failures.append(f"{url}: {error}")
			return None
		element = page.select_one(self.body)
		html = element.decode_contents() if element else ""
		if "<img" not in html and not BeautifulSoup(html, "html.parser").get_text(strip=True):
			message = _("No post text found. The post may be on another site, or need a sign-in.")
			self.failures.append(f"{url}: {message}")
			return None
		return html


def first_text(item: Tag, names: tuple[str, ...]) -> str | None:
	for name in names:
		if (tag := item.find(name)) and tag.get_text(strip=True):
			return tag.get_text(strip=True)
	return None


def get_html(item: Tag, names: tuple[str, ...]) -> str:
	for name in names:
		if tag := item.find(name):
			# Atom may hold the post as XHTML elements, not as escaped text
			return tag.decode_contents() if tag.get("type") == "xhtml" else tag.get_text()
	return ""


def get_author(item: Tag) -> str | None:
	"""dc:creator, or Atom's author name. RSS's own author is an email address, so it comes last.
	An Atom entry with no author has the feed's."""
	if name := first_text(item, ("dc:creator",)):
		return name
	author = item.find("author") or item.parent.find("author", recursive=False)
	if author and (name := author.find("name")):
		return name.get_text(strip=True)
	return (author and author.get_text(strip=True)) or None


def get_cover_image(item: Tag) -> str | None:
	for tag in item.find_all(["media:content", "media:thumbnail", "enclosure"]):
		is_image = tag.name == "thumbnail" or (tag.get("medium") or tag.get("type") or "").startswith("image")
		if is_image and tag.get("url"):
			return tag["url"]
	return None
