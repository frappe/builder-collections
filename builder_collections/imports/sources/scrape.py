"""A blog with no feed, read with a recipe of CSS selectors that Bob writes and the server runs."""

import time
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin

import frappe
import soupsieve
from bs4 import BeautifulSoup
from frappe import _

from builder_collections.imports.records import BLOG_COLUMNS, ImportedRecord
from builder_collections.imports.sources.base import Source, fetch, parse_date, take_cover_image

# a recipe's fields: title, and the blog columns that a page shows once
POST_FIELDS = ("title", "body", "excerpt", "published_on", "cover_image", "author", "tags")
MAX_PAGES = 50
MAX_POSTS = 500


@dataclass
class Recipe:
	"""A field selector may end in @attribute to read that attribute, such as "time@datetime"."""

	index_url: str
	post_links: str
	fields: dict[str, str]
	next_page: str | None = None
	max_pages: int = 10

	@classmethod
	def from_config(cls, config: dict) -> "Recipe":
		recipe = cls(
			index_url=config.get("index_url") or "",
			post_links=config.get("post_links") or "",
			fields=config.get("fields") or {},
			next_page=config.get("next_page") or None,
			max_pages=int(config.get("max_pages") or 10),
		)
		recipe.validate()
		return recipe

	def validate(self) -> None:
		errors = []
		if not self.index_url or not self.post_links:
			errors.append(_("A recipe needs index_url and post_links."))
		if missing := {"title", "body"} - set(self.fields):
			errors.append(_("A recipe needs selectors for {0}.").format(", ".join(sorted(missing))))
		if unknown := set(self.fields) - set(POST_FIELDS):
			errors.append(
				_("Recipe fields can be {0}, not {1}.").format(
					", ".join(POST_FIELDS), ", ".join(sorted(unknown))
				)
			)
		if not 1 <= self.max_pages <= MAX_PAGES:
			errors.append(_("max_pages must be between 1 and {0}.").format(MAX_PAGES))
		selectors = [
			self.post_links,
			self.next_page,
			*(spec.partition("@")[0] for spec in self.fields.values()),
		]
		for selector in filter(None, selectors):
			try:
				soupsieve.compile(selector)
			except soupsieve.SelectorSyntaxError:
				errors.append(_("{0} is not a valid CSS selector.").format(selector))
		if errors:
			frappe.throw("\n".join(errors))


class ScrapedSite(Source):
	# seconds between two requests, so an import does not load the blog's server
	request_delay = 1.0
	# each record is a page to fetch, so a check reads only the first ones
	check_limit = 3

	def __init__(self, recipe: Recipe):
		super().__init__()
		self.recipe = recipe
		self.has_fetched = False

	@classmethod
	def from_config(cls, config: dict) -> "ScrapedSite":
		return cls(Recipe.from_config(config))

	@property
	def columns(self):
		"""The recipe's fields. A post's lead image is its cover when the recipe names none."""
		names = [name for name in self.recipe.fields if name != "title"]
		if "body" in names and "cover_image" not in names:
			names.append("cover_image")
		return [BLOG_COLUMNS[name] for name in names]

	def get_records(self) -> Iterator[ImportedRecord]:
		for url in self.get_post_urls():
			try:
				yield self.get_post(url)
			except frappe.ValidationError as error:
				self.failures.append(f"{url}: {error}")

	def get_post_urls(self) -> Iterator[str]:
		"""Each post link once, across the index pages, up to MAX_POSTS."""
		seen, page_url = set(), self.recipe.index_url
		for _page in range(self.recipe.max_pages):
			post_urls, next_url = self.get_index_page(page_url)
			for url in post_urls:
				if url in seen:
					continue
				if len(seen) == MAX_POSTS:
					self.failures.append(
						_("The import stops at {0} posts. {1} and later are skipped.").format(MAX_POSTS, url)
					)
					return
				seen.add(url)
				yield url
			if not next_url or next_url == page_url:
				return
			page_url = next_url

	def get_index_page(self, url: str) -> tuple[list[str], str | None]:
		"""The post links on one index page, in page order, and the next page's URL."""
		soup = self.get_soup(url)
		links = [
			urldefrag(urljoin(url, a["href"])).url
			for a in soup.select(self.recipe.post_links)
			if a.get("href")
		]
		next_link = self.recipe.next_page and soup.select_one(self.recipe.next_page)
		next_url = urljoin(url, next_link["href"]) if next_link and next_link.get("href") else None
		return list(dict.fromkeys(links)), next_url

	def get_post(self, url: str) -> ImportedRecord:
		soup = self.get_soup(url)
		values = {name: pick(soup, spec, name) for name, spec in self.recipe.fields.items()}
		if not values.get("title"):
			frappe.throw(_("No title found."))
		body = values.get("body") or ""
		if (
			"body" in values
			and "<img" not in body
			and not BeautifulSoup(body, "html.parser").get_text(strip=True)
		):
			frappe.throw(_("No post text found. The page may need a sign-in."))
		if "body" in values and not values.get("cover_image"):
			values["cover_image"], values["body"] = take_cover_image(body)
		if "published_on" in values:
			values["published_on"] = parse_date(values["published_on"])
		return ImportedRecord(title=values.pop("title"), values=values, source_url=url)

	def get_soup(self, url: str) -> BeautifulSoup:
		if self.has_fetched:
			time.sleep(self.request_delay)
		self.has_fetched = True
		return BeautifulSoup(fetch(url).content, "lxml")


def pick(soup: BeautifulSoup, spec: str, name: str) -> str | list[str] | None:
	"""The body keeps its inner HTML. Tags are every element the selector finds."""
	selector, _at, attribute = spec.partition("@")
	if name == "tags":
		return [read(element, attribute) for element in soup.select(selector)]
	element = soup.select_one(selector)
	if element is None:
		return None
	return element.decode_contents() if name == "body" and not attribute else read(element, attribute)


def read(element, attribute: str) -> str:
	return element.get(attribute) if attribute else element.get_text(" ", strip=True)
