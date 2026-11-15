"""What a page may read of one collection's entries, in CMS words.

Pages read past permissions, because visitors are often Guests. So a read touches public
fields only, and without drafts it sees published entries only. The dashboard reads and
writes entries through Frappe, with the user's permissions, and does not use this module.
"""

import frappe

from builder_cms.collections.query import EntryQuery
from builder_cms.collections.references import MultiReference


class PageEntries:
	def __init__(self, schema, include_drafts: bool = False):
		self.schema = schema
		self.include_drafts = include_drafts
		self.doctype = schema.doctype
		self.entry_query = EntryQuery(schema)

	@property
	def references(self) -> dict[str, MultiReference]:
		return {
			field.fieldname: MultiReference(field)
			for field in self.schema.fields
			if field.fieldtype == "Table MultiSelect"
		}

	def query(
		self,
		fields: list[str] | None = None,
		filters: dict | list | None = None,
		order_by: str = "modified desc",
		start: int = 0,
		page_length: int = 20,
	) -> list[dict]:
		"""Each entry has name, title, slug, published, and modified, plus the fields asked for."""
		references = self.references
		wanted = self.entry_query.read_fields(fields, references)
		rows = frappe.get_all(
			self.doctype,
			fields=self.entry_query.get_select(wanted, references),
			filters=self.entry_query.read_filters(filters, published_only=not self.include_drafts),
			order_by=self.entry_query.read_order_by(order_by),
			start=start,
			page_length=self.entry_query.read_page_length(page_length),
		)
		wanted_references = {name: references[name] for name in wanted if name in references}
		return [self.describe(row, wanted_references) for row in rows]

	def describe(self, row: dict, references: dict) -> dict:
		entry = self.entry_query.describe(row)
		entry.update({name: each.to_names(row.get(name)) for name, each in references.items()})
		return entry
