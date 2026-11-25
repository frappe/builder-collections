"""What an import reads before it starts: the feed of a blog, and the records of a source."""

from datetime import datetime
from itertools import islice
from urllib.parse import urljoin

import frappe
import requests
from bs4 import BeautifulSoup

from builder_collections.imports.page_inspector import PageInspector
from builder_collections.imports.records import Column, ImportedRecord
from builder_collections.imports.sources import get_source
from builder_collections.imports.sources.base import FetchedFile, Source, fetch, split_list
from builder_collections.imports.sources.feed import FeedSource
from builder_collections.imports.sources.scrape import ScrapedSite
from builder_collections.imports.values import is_empty

HTML_TYPES = ("text/html", "application/xhtml+xml")
# a JSON feed lists posts too, but the feed source reads XML only
XML_FEED_TYPES = ("application/rss+xml", "application/atom+xml")
# where blogs keep their feed, tried when a page cannot be read or lists no feed
FEED_PATHS = ("feed", "rss", "feed.xml", "rss.xml", "atom.xml", "index.xml")
# a feed names itself in its first element, after an XML declaration and maybe a stylesheet
FEED_SNIFF_BYTES = 1000
SAMPLE_RECORDS = 3
PREVIEW_CHARACTERS = 300
# a check of a large export reads this many records, for the count and the names references need
MAX_CHECK_RECORDS = 5000
MAX_COLUMN_VALUES = 200


def with_scheme(url: str) -> str:
	"""An address as people type it, such as example.com, is read over https."""
	url = url.strip()
	return url if "://" in url else f"https://{url}"


def find_feed(url: str) -> str | None:
	"""The feed at `url`, the first feed that the page at `url` lists, or a feed at a usual path under it.
	A site may refuse its pages to a server, as with a bot check, and still serve its feed."""
	page = try_fetch(url)
	if page and page.content_type not in HTML_TYPES:
		return page.url
	return (page and get_listed_feed(page)) or guess_feed(url)


def try_fetch(url: str) -> FetchedFile | None:
	"""None when the address cannot be read, as the import then tries another one. A private address
	still stops it."""
	try:
		return fetch(url)
	except frappe.ValidationError:
		# the error is not the user's to see, as another address may work
		frappe.clear_last_message()
		return None
	except requests.RequestException:
		return None


def get_listed_feed(page: FetchedFile) -> str | None:
	feeds = PageInspector(BeautifulSoup(page.content, "lxml"), page.url).get_feeds()
	return next((feed["url"] for feed in feeds if feed["type"] in XML_FEED_TYPES), None)


def guess_feed(url: str) -> str | None:
	base = url if url.endswith("/") else f"{url}/"
	for path in FEED_PATHS:
		file = try_fetch(urljoin(base, path))
		if file and file.content_type not in HTML_TYPES and is_feed(file.content):
			return file.url
	return None


def is_feed(content: bytes) -> bool:
	start = content[:FEED_SNIFF_BYTES].lower()
	return b"<rss" in start or b"<feed" in start or b"<rdf:rdf" in start


def preview_source(config: dict) -> dict:
	"""The columns, the first records as the import would read them, and the values a reference
	could match. A source that reads its records in one go is read whole, so the count is known."""
	source = get_source(config)
	preview = {}
	if isinstance(source, ScrapedSite):
		post_urls, next_url = source.get_index_page(source.recipe.index_url)
		preview["first_index_page"] = {"post_links": len(post_urls), "next_page": next_url}
	records, samples = read_records(source, config)
	return {
		**preview,
		"columns": [column.as_dict() for column in source.columns],
		"count": None if source.check_limit else len(records),
		"sample_records": [describe_record(record, source.columns) for record in samples],
		"column_values": get_column_values(records, source.columns),
		# a reference to a record of this same import is not missing: the run makes it
		"record_names": list(
			dict.fromkeys(name for record in records for name in (record.title, record.entry_slug))
		),
		# a required field whose column some records leave empty needs a value for them
		"read": len(records),
		"filled": {
			column.name: sum(not is_empty(record.values.get(column.name)) for record in records)
			for column in source.columns
		},
		"failures": source.failures,
	}


def read_records(source: Source, config: dict) -> tuple[list[ImportedRecord], list[ImportedRecord]]:
	"""The records a check counts, and the ones it shows. A feed whose posts are read from their pages is
	counted from the feed alone, every item, and only its samples read their pages."""
	if isinstance(source, FeedSource) and source.reads_pages:
		source.reads_pages = False
		records = list(islice(source.get_records(), MAX_CHECK_RECORDS))
		pages = get_source(config)
		samples = list(islice(pages.get_records(), SAMPLE_RECORDS))
		source.failures += pages.failures
		return records, samples
	records = list(islice(source.get_records(), source.check_limit or MAX_CHECK_RECORDS))
	return records, records[:SAMPLE_RECORDS]


def describe_record(record: ImportedRecord, columns: list[Column]) -> dict:
	values = {column.name: describe_value(record.values.get(column.name), column) for column in columns}
	return {
		"title": record.title,
		"slug": record.entry_slug,
		"source_url": record.source_url,
		"values": values,
	}


def describe_value(value, column: Column):
	if column.kind == "html":
		html = str(value or "")
		text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
		return {"text": text[:PREVIEW_CHARACTERS], "length": len(text), "images": html.count("<img")}
	if isinstance(value, datetime):
		return value.date().isoformat()
	return value[:PREVIEW_CHARACTERS] if isinstance(value, str) else value


def get_column_values(records: list[ImportedRecord], columns: list[Column]) -> dict[str, list[str]]:
	"""The names a column holds, for the columns that could fill a reference. A text column with many
	values is a column of free text, so it has none."""
	column_values = {}
	for column in columns:
		if column.kind not in ("text", "person", "list"):
			continue
		values = [record.values.get(column.name) for record in records]
		names = list(dict.fromkeys(name for value in values for name in split_list(value)))
		if column.kind != "text" or len(names) <= MAX_COLUMN_VALUES:
			column_values[column.name] = names[:MAX_COLUMN_VALUES]
	return column_values
