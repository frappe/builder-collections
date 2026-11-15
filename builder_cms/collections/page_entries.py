"""What a page may read of one collection's entries, in CMS words.

Pages read past permissions, because visitors are often Guests. So a read touches public
fields only, and without drafts it sees published entries only. That includes references:
a draft entry that a reference points at is left out, so not even its name reaches a Guest.

The dashboard reads and writes entries through Frappe, with the user's permissions, and
does not use this module.
"""

import frappe

from builder_cms.collections.query import STANDARD_KEYS, to_frappe_query
from builder_cms.collections.references import get_multi_references
from builder_cms.collections.registry import get_collection_doctype, is_collection


class PageEntries:
	def __init__(self, schema, include_drafts: bool = False):
		self.schema = schema
		self.include_drafts = include_drafts

	def query(
		self,
		fields: list[str] | None = None,
		filters: dict | list | None = None,
		order_by: str = "modified desc",
		start: int = 0,
		page_length: int = 20,
	) -> list[dict]:
		"""Each entry has name, title, slug, published, and modified, plus the fields asked for."""
		frappe_query = to_frappe_query(
			self.schema, fields, filters, order_by, start, page_length, published_only=not self.include_drafts
		)
		# the rows are in CMS words already. Only multi-references need turning into entry names
		entries = frappe.get_all(self.schema.doctype, **frappe_query)
		# to_frappe_query refused any field the collection does not have
		fields = [field for field in fields or () if field not in STANDARD_KEYS]
		references = {
			name: each for name, each in get_multi_references(self.schema).items() if name in fields
		}
		for entry in entries:
			for name, reference in references.items():
				entry[name] = reference.to_names(entry.get(name))
		if not self.include_drafts:
			for fieldname, target in self.get_reference_targets(fields, references).items():
				hide_drafts(entries, fieldname, target)
		return entries

	def get_reference_targets(self, fields: list[str], references: dict) -> dict[str, str]:
		"""The collection each asked-for reference points at, by fieldname."""
		links = {field.fieldname: field.options for field in self.schema.fields if field.fieldtype == "Link"}
		targets = {
			name: references[name].links_to if name in references else links.get(name) for name in fields
		}
		return {name: target for name, target in targets.items() if is_collection(target)}


def hide_drafts(entries: list[dict], fieldname: str, target: str) -> None:
	"""Keeps only the published entries of `target` in each entry's `fieldname`, a name or a list of names."""
	names = set()
	for entry in entries:
		value = entry.get(fieldname)
		names.update(value if isinstance(value, list) else [value] if value else [])
	published = get_published_names(target, names)
	for entry in entries:
		value = entry.get(fieldname)
		if isinstance(value, list):
			entry[fieldname] = [name for name in value if name in published]
		else:
			entry[fieldname] = value if value in published else None


def get_published_names(target: str, names: set[str]) -> set[str]:
	if not names:
		return set()
	published_field = frappe.get_cached_doc(get_collection_doctype(target), target).schema.published_field
	filters = {"name": ["in", list(names)], published_field: 1}
	return set(frappe.get_all(target, filters=filters, pluck="name"))
