"""RSS 2.0 and Atom feeds. Medium, Substack, Ghost, WordPress and most static site generators publish one."""

from collections.abc import Iterator
from urllib.parse import urljoin

import frappe
from bs4 import BeautifulSoup, Tag
from frappe import _

from builder_collections.blog_import.sources.base import ImportedPost, Source, fetch, parse_date

# the full post comes first, a summary only when the feed has nothing more
BODY_TAGS = ("content:encoded", "content", "description", "summary")
DATE_TAGS = ("pubDate", "published", "dc:date", "updated")


class FeedSource(Source):
	def __init__(self, url: str):
		super().__init__()
		self.url = url

	@classmethod
	def from_config(cls, config: dict) -> "FeedSource":
		if not config.get("url"):
			frappe.throw(_("A feed source needs its url."))
		return cls(config["url"])

	def get_posts(self) -> Iterator[ImportedPost]:
		file = fetch(self.url)
		soup = BeautifulSoup(file.content, "xml")
		if not soup.find(["rss", "feed", "RDF"]):
			frappe.throw(_("{0} is not an RSS or Atom feed.").format(self.url))
		for item in soup.find_all(["item", "entry"]):
			if post := self.to_post(item, file.url):
				yield post

	def to_post(self, item: Tag, base_url: str) -> ImportedPost | None:
		link = item.find("link", rel="alternate") or item.find("link")
		url = link and (link.get("href") or link.get_text(strip=True))
		title = item.find("title")
		if not url or not title:
			self.failures.append(_("A feed item has no link or title, so it was left out."))
			return None
		return ImportedPost(
			title=title.get_text(strip=True),
			source_url=urljoin(base_url, url),
			body=get_body(item),
			cover_image=get_cover_image(item),
			published_on=parse_date(first_text(item, DATE_TAGS)),
		)


def first_text(item: Tag, names: tuple[str, ...]) -> str | None:
	for name in names:
		if (tag := item.find(name)) and tag.get_text(strip=True):
			return tag.get_text(strip=True)
	return None


def get_body(item: Tag) -> str:
	for name in BODY_TAGS:
		if tag := item.find(name):
			# Atom may hold the post as XHTML elements, not as escaped text
			return tag.decode_contents() if tag.get("type") == "xhtml" else tag.get_text()
	return ""


def get_cover_image(item: Tag) -> str | None:
	for tag in item.find_all(["media:content", "media:thumbnail", "enclosure"]):
		is_image = tag.name == "thumbnail" or (tag.get("medium") or tag.get("type") or "").startswith("image")
		if is_image and tag.get("url"):
			return tag["url"]
	return None
