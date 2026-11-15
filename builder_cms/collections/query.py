"""Turns a query in CMS words into a Frappe query that touches public fields only.

Callers say `title`, `slug`, and `published`, whatever the DocType calls them.
"""

import frappe
from frappe import _

STANDARD_KEYS = ("name", "title", "slug", "published", "modified")
OPERATORS = frozenset({"=", "!=", "in", "like", ">", "<"})
MAX_PAGE_LENGTH = 200


class EntryQuery:
	def __init__(self, schema):
		self.schema = schema
		self.columns = {field.fieldname for field in schema.fields if field.fieldtype != "Table MultiSelect"}
		self.vocabulary = {
			"name": "name",
			"modified": "modified",
			"title": schema.title_field,
			"slug": schema.slug_field,
			"published": schema.published_field,
		}

	def to_column(self, key: str) -> str:
		"""A CMS word or a public field, as the column the database knows."""
		column = self.vocabulary.get(key) or (key if key in self.columns else None)
		if not column:
			frappe.throw(_("{0} is not a field of this collection.").format(key))
		return column

	def get_extra_fields(self, fields: list[str] | None, references: dict) -> list[str]:
		public = self.columns | set(references)
		unknown = set(fields or ()) - public - set(STANDARD_KEYS)
		if unknown:
			frappe.throw(_("This collection has no fields {0}.").format(", ".join(sorted(unknown))))
		return [field for field in fields or () if field not in STANDARD_KEYS]

	def get_select_fields(self, fields: list[str], references: dict) -> list:
		standard = [column for column in self.vocabulary.values() if column]
		columns = [field for field in fields if field not in references]
		children = [references[field].child_query for field in fields if field in references]
		return [*dict.fromkeys([*standard, *columns]), *children]

	def get_conditions(self, filters: dict | list | None, published_only: bool) -> list[list]:
		rows = filters.items() if isinstance(filters, dict) else (filters or ())
		conditions = [self.get_condition(*self.split_filter(row)) for row in rows]
		if published_only and self.schema.published_field:
			conditions.append([self.schema.published_field, "=", 1])
		return conditions

	def split_filter(self, row) -> tuple:
		if len(row) == 2:
			return row[0], "=", row[1]
		if len(row) == 3:
			return tuple(row)
		frappe.throw(_("A filter is [field, operator, value]."))

	def get_condition(self, key: str, operator: str, value) -> list:
		if operator not in OPERATORS:
			frappe.throw(_("Filters can use {0}.").format(", ".join(sorted(OPERATORS))))
		return [self.to_column(key), operator, value]

	def get_order_by(self, order_by: str) -> str:
		key, _space, direction = order_by.strip().partition(" ")
		direction = direction.strip().lower() or "asc"
		if direction not in ("asc", "desc"):
			frappe.throw(_("Sort by a field, then asc or desc."))
		return f"{self.to_column(key)} {direction}"

	def assert_page_length(self, page_length: int) -> None:
		if not 0 < page_length <= MAX_PAGE_LENGTH:
			frappe.throw(_("Ask for 1 to {0} entries at a time.").format(MAX_PAGE_LENGTH))

	def describe(self, row: dict) -> dict:
		"""The standard keys under their CMS names, then the public fields."""
		published = self.schema.published_field
		standard = {
			"name": row.get("name"),
			"modified": row.get("modified"),
			"title": row.get(self.schema.title_field),
			"slug": row.get(self.schema.slug_field),
			"published": row.get(published) if published else 1,
		}
		return {**{key: value for key, value in row.items() if key in self.columns}, **standard}
