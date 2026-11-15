"""What a page may read of one collection's entries, in CMS words.

Pages read past permissions, because visitors are often Guests. So a read touches the
collection's fields only, and without drafts it sees published entries only. That includes
references: a draft that a reference points at is left out, so not even its name reaches a Guest.

The dashboard reads and writes entries through Frappe, with the user's permissions, and
does not use this module.
"""

import frappe

from builder_cms.collections.query import to_frappe_query
from builder_cms.collections.references import get_links_to, get_multi_references
from builder_cms.collections.registry import get_collection_doctype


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
	entries = frappe.get_all(schema.doctype, **frappe_query)
	flatten_multi_references(schema, entries, fields or [])
	if not include_drafts:
		hide_draft_references(schema, entries, fields or [])
	return entries


def flatten_multi_references(schema, entries: list[dict], fields: list[str]) -> None:
	"""A multi-reference comes back as child rows, such as `[{"entry": "a1"}]`. A page gets `["a1"]`."""
	for fieldname, reference in get_multi_references(schema).items():
		if fieldname not in fields:
			continue
		for entry in entries:
			entry[fieldname] = reference.to_names(entry.get(fieldname))


def hide_draft_references(schema, entries: list[dict], fields: list[str]) -> None:
	"""Removes references to draft entries, so a Guest never learns that a draft exists.

	A post whose tags are `["a1", "c3"]`, where `c3` is a draft, keeps `["a1"]`.
	A post whose topic is the draft `c3` gets no topic.
	"""
	for field in schema.fields:
		links_to = get_links_to(field) if field.fieldname in fields else None
		if not links_to:
			continue
		published = get_published_names(links_to, get_referenced_names(entries, field.fieldname))
		for entry in entries:
			entry[field.fieldname] = keep_published(entry.get(field.fieldname), published)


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


def keep_published(value: list[str] | str | None, published: set[str]) -> list[str] | str | None:
	"""A list keeps its published names. A single name stays only if it is published."""
	if isinstance(value, list):
		return [name for name in value if name in published]
	return value if value in published else None


def get_published_names(collection: str, names: set[str]) -> set[str]:
	"""Which of `names` are published entries of `collection`, in one query."""
	if not names:
		return set()
	published_field = frappe.get_cached_doc(
		get_collection_doctype(collection), collection
	).schema.published_field
	filters = {"name": ["in", list(names)], published_field: 1}
	return set(frappe.get_all(collection, filters=filters, pluck="name"))
