"""A multi-reference: a Table MultiSelect whose child DocType holds one Link. Callers see a list of entry names."""

import frappe

from builder_collections.collections.registry import is_collection


class MultiReference:
	def __init__(self, field):
		self.fieldname = field.fieldname
		self.doctype = field.options

	@property
	def link_field(self):
		return next(field for field in frappe.get_meta(self.doctype).fields if field.fieldtype == "Link")

	@property
	def links_to(self) -> str:
		return self.link_field.options

	@property
	def child_query(self) -> dict:
		return {self.fieldname: [self.link_field.fieldname]}

	def to_names(self, rows: list[dict] | None) -> list[str]:
		return [row[self.link_field.fieldname] for row in rows or []]


def get_links_to(field) -> str | None:
	"""The collection a reference field links to. None for other fields and for Links outside the collections, such as User."""
	if field.fieldtype == "Table MultiSelect":
		links_to = MultiReference(field).links_to
	elif field.fieldtype == "Link":
		links_to = field.options
	else:
		return None
	return links_to if is_collection(links_to) else None


def get_multi_references(schema) -> dict[str, MultiReference]:
	"""The collection's multi-reference fields, by fieldname. They have no column, only child rows."""
	return {
		field.fieldname: MultiReference(field)
		for field in schema.fields
		if field.fieldtype == "Table MultiSelect"
	}
