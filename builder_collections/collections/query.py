"""Turns a page's query, in collection words, into a query that touches the collection's fields only.

Callers say `title`, `slug`, and `published`, whatever the DocType calls them. The schema runs it:
a mapped one with `frappe.get_all`, an owned one on `Builder Collection Entry`.
"""

import frappe
from frappe import _

from builder_collections.collections.references import get_multi_references

STANDARD_KEYS = ("name", "title", "slug", "published", "modified")
OPERATORS = frozenset({"=", "!=", "in", "like", ">", "<"})
MAX_PAGE_LENGTH = 200


def to_frappe_query(
	schema,
	fields: list[str] | None = None,
	filters: dict | list | None = None,
	order_by: str = "modified desc",
	start: int = 0,
	page_length: int = 20,
	published_only: bool = True,
) -> dict:
	"""Arguments for `schema.get_entries`. Refuses a field, operator, or sort the collection does not allow."""
	references = get_multi_references(schema)
	# a multi-reference holds a list, so a page can show it but not filter or sort by it
	lists = {field.fieldname for field in schema.fields if field.fieldtype == "Table MultiSelect"}
	columns = {field.fieldname for field in schema.fields} - lists
	standard_columns = {
		"name": "name",
		"modified": "modified",
		"title": schema.title_field,
		"slug": schema.slug_field,
		"published": schema.published_field,
	}

	def to_column(key: str) -> str:
		"""A collection word or one of the collection's columns. Anything else, such as `author.email`, is refused."""
		column = standard_columns.get(key) or (key if key in columns else None)
		if not column:
			frappe.throw(_("{0} is not a field of this collection.").format(key))
		return column

	unknown = set(fields or ()) - columns - lists - set(STANDARD_KEYS)
	if unknown:
		frappe.throw(_("This collection has no fields {0}.").format(", ".join(sorted(unknown))))
	if not 0 < page_length <= MAX_PAGE_LENGTH:
		frappe.throw(_("Ask for 1 to {0} entries at a time.").format(MAX_PAGE_LENGTH))
	extra_fields = [field for field in fields or () if field not in STANDARD_KEYS]

	conditions = []
	for row in filters.items() if isinstance(filters, dict) else (filters or ()):
		if len(row) == 2:
			row = (row[0], "=", row[1])
		elif len(row) != 3:
			frappe.throw(_("A filter is [field, operator, value]."))
		key, operator, value = row
		if operator not in OPERATORS:
			frappe.throw(_("Filters can use {0}.").format(", ".join(sorted(OPERATORS))))
		conditions.append([to_column(key), operator, value])
	# last, so no filter of the caller can undo it
	if published_only:
		conditions.append([schema.published_field, "=", 1])

	sort_key, _space, direction = order_by.strip().partition(" ")
	direction = direction.strip().lower() or "asc"
	if direction not in ("asc", "desc"):
		frappe.throw(_("Sort by a field, then asc or desc."))

	# rows come back in collection words, so `full_name as title` on a mapped User
	standard = [key if column == key else f"{column} as {key}" for key, column in standard_columns.items()]
	plain = [field for field in extra_fields if field not in references]
	children = [references[field].child_query for field in extra_fields if field in references]
	return {
		"fields": [*standard, *plain, *children],
		"filters": conditions,
		"order_by": f"{to_column(sort_key)} {direction}",
		"start": start,
		"page_length": page_length,
	}
