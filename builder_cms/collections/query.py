"""Turns a page's query, in CMS words, into arguments for `frappe.get_all` that touch the collection's fields only.

Callers say `title`, `slug`, and `published`, whatever the DocType calls them.
"""

import frappe
from frappe import _

from builder_cms.collections.references import get_multi_references

STANDARD_KEYS = ("name", "title", "slug", "published", "modified")
OPERATORS = frozenset({"=", "!=", "in", "like", ">", "<"})
MAX_PAGE_LENGTH = 200


class EntryQuery:
	def __init__(self, schema):
		self.schema = schema
		self.references = get_multi_references(schema)
		self.columns = {field.fieldname for field in schema.fields if field.fieldname not in self.references}
		self.vocabulary = {
			"name": "name",
			"modified": "modified",
			"title": schema.title_field,
			"slug": schema.slug_field,
			"published": schema.published_field,
		}

	def to_frappe_query(
		self,
		fields: list[str] | None = None,
		filters: dict | list | None = None,
		order_by: str = "modified desc",
		start: int = 0,
		page_length: int = 20,
		published_only: bool = True,
	) -> dict:
		"""Arguments for `frappe.get_all`. Refuses a field, operator, or sort the collection does not allow."""
		extra_fields = self.get_extra_fields(fields)
		self.assert_page_length(page_length)
		return {
			"fields": self.get_select_fields(extra_fields),
			"filters": self.get_conditions(filters, published_only),
			"order_by": self.get_order_by(order_by),
			"start": start,
			"page_length": page_length,
		}

	def get_extra_fields(self, fields: list[str] | None) -> list[str]:
		"""The asked-for fields beyond the standard keys, which every entry has anyway."""
		unknown = set(fields or ()) - self.columns - set(self.references) - set(STANDARD_KEYS)
		if unknown:
			frappe.throw(_("This collection has no fields {0}.").format(", ".join(sorted(unknown))))
		return [field for field in fields or () if field not in STANDARD_KEYS]

	def get_select_fields(self, extra_fields: list[str]) -> list:
		"""Duplicates go, because one column can back two standard keys."""
		columns = [field for field in extra_fields if field not in self.references]
		children = [self.references[field].child_query for field in extra_fields if field in self.references]
		return [*dict.fromkeys([*self.vocabulary.values(), *columns]), *children]

	def get_conditions(self, filters: dict | list | None, published_only: bool) -> list[list]:
		"""The published rule goes last, so no filter of the caller can undo it."""
		rows = filters.items() if isinstance(filters, dict) else (filters or ())
		conditions = [self.get_condition(*self.split_filter(row)) for row in rows]
		if published_only:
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

	def to_column(self, key: str) -> str:
		"""A CMS word or one of the collection's columns. Anything else, such as `author.email`, is refused."""
		column = self.vocabulary.get(key) or (key if key in self.columns else None)
		if not column:
			frappe.throw(_("{0} is not a field of this collection.").format(key))
		return column
