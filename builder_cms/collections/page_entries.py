"""What a page may read of one collection's entries, in CMS words.

Pages read past permissions, because visitors are often Guests. So a read touches the
collection's fields only, and without drafts it sees published entries only. That includes
references: a draft that a reference points at is left out, so not even its name reaches a Guest.

The dashboard reads and writes entries through Frappe, with the user's permissions, and
does not use this module.
"""

import frappe

from builder_cms.collections.query import to_frappe_query
from builder_cms.collections.references import get_multi_references
from builder_cms.collections.registry import get_collection_doctype, is_collection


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
	for fieldname, target in get_reference_targets(schema, fields).items():
		published = get_published_names(target, get_referenced_names(entries, fieldname))
		for entry in entries:
			entry[fieldname] = keep_published(entry.get(fieldname), published)


def get_reference_targets(schema, fields: list[str]) -> dict[str, str]:
	"""The collection each asked-for reference points at, such as `{"topic": "CMS Tag", "tags": "CMS Tag"}`.

	A Link to a DocType that is not a collection, such as User, is not a CMS entry, so it is left out.
	"""
	multi_references = get_multi_references(schema)
	targets = {}
	for field in schema.fields:
		if field.fieldname not in fields:
			continue
		if field.fieldname in multi_references:
			target = multi_references[field.fieldname].links_to
		elif field.fieldtype == "Link":
			target = field.options
		else:
			continue
		if is_collection(target):
			targets[field.fieldname] = target
	return targets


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


def get_published_names(target: str, names: set[str]) -> set[str]:
	"""Which of `names` are published entries of the collection `target`, in one query."""
	if not names:
		return set()
	published_field = frappe.get_cached_doc(get_collection_doctype(target), target).schema.published_field
	filters = {"name": ["in", list(names)], published_field: 1}
	return set(frappe.get_all(target, filters=filters, pluck="name"))
