"""What a page may read of one collection's entries, in collection words.

Pages read past permissions, because visitors are often Guests. So a read touches the
collection's fields only, and without drafts it sees published entries only. That includes
references: a page gets the titles of the entries they hold, and a draft's title never reaches a Guest.

The dashboard reads and writes entries with the user's permissions, through `entries_api`,
and does not use this module.
"""

from builder_collections.collections.query import to_frappe_query
from builder_collections.collections.references import get_links_to, get_multi_references
from builder_collections.collections.registry import get_cached_collection


def query_page_entries(
	schema,
	fields: list[str] | None = None,
	filters: dict | list | None = None,
	order_by: str = "modified desc",
	start: int = 0,
	page_length: int = 20,
	include_drafts: bool = False,
) -> list[dict]:
	"""Each entry has name, title, slug, published, and modified, plus the fields asked for.

	`to_frappe_query` refuses any field, filter, or sort the collection does not allow.
	"""
	# TODO: a Builder user who cannot read a collection can still publish a page that lists it.
	# Check on publish that the publisher can read every collection the page lists.
	frappe_query = to_frappe_query(
		schema, fields, filters, order_by, start, page_length, published_only=not include_drafts
	)
	entries = schema.get_entries(frappe_query)
	flatten_multi_references(schema, entries, fields or [])
	show_reference_titles(schema, entries, fields or [], include_drafts)
	return entries


def flatten_multi_references(schema, entries: list[dict], fields: list[str]) -> None:
	"""A multi-reference comes back as child rows, such as `[{"entry": "a1"}]`. A page gets `["a1"]`."""
	for fieldname, reference in get_multi_references(schema).items():
		if fieldname not in fields:
			continue
		for entry in entries:
			entry[fieldname] = reference.to_names(entry.get(fieldname))


def show_reference_titles(schema, entries: list[dict], fields: list[str], include_drafts: bool) -> None:
	"""Replaces entry names with titles. Without drafts, references to drafts go, so a Guest never learns
	that a draft exists.

	A post whose tags are `["a1", "c3"]`, where `c3` is a draft, gets `["News"]`.
	A post whose topic is the draft `c3` gets no topic.
	"""
	for field in schema.fields:
		links_to = get_links_to(field) if field.fieldname in fields else None
		if not links_to:
			continue
		names = get_referenced_names(entries, field.fieldname)
		titles = get_titles(links_to, names, published_only=not include_drafts)
		for entry in entries:
			entry[field.fieldname] = to_titles(entry.get(field.fieldname), titles)


def get_referenced_names(entries: list[dict], fieldname: str) -> set[str]:
	"""Every entry name in `fieldname` across all entries. A multi-reference holds a list, a reference one name."""
	names = set()
	for entry in entries:
		value = entry.get(fieldname)
		if isinstance(value, list):
			names.update(value)
		elif value:
			names.add(value)
	return names


def to_titles(value: list[str] | str | None, titles: dict[str, str]) -> list[str] | str | None:
	if isinstance(value, list):
		return [titles[name] for name in value if name in titles]
	return titles.get(value)


def get_titles(collection: str, names: set[str], published_only: bool) -> dict[str, str]:
	"""The titles of `names` in `collection`, in one query."""
	if not names:
		return {}
	return get_cached_collection(collection).schema.get_titles(names, published_only)
