"""What a collection's entries hold, and where. An owned schema keeps its fields as rows of the
collection and its entries in `Builder Collection Entry`. A mapped schema only reads another DocType."""

import re
import unicodedata

import frappe
from frappe import _
from frappe.model import default_fields, no_value_fields

from builder_collections.collections.entries import (
	count_entries,
	delete_collection_entries,
	get_titles,
	remove_data_key,
	select_entries,
)
from builder_collections.collections.registry import COLLECTION_DOCTYPES, FIELD_DOCTYPE, is_collection

# an owned collection is named `Collection <label>`
PREFIX = "Collection "
PUBLISHED_CUSTOM_FIELD = "collection_published"

STANDARD_FIELDS = (
	{"fieldname": "title", "label": "Title", "fieldtype": "Data", "reqd": 1, "in_standard_filter": 1},
	{"fieldname": "slug", "label": "Slug", "fieldtype": "Data", "reqd": 1, "in_standard_filter": 0},
	{
		"fieldname": "published",
		"label": "Published",
		"fieldtype": "Check",
		"reqd": 0,
		"in_standard_filter": 0,
	},
)
STANDARD_FIELDNAMES = frozenset(field["fieldname"] for field in STANDARD_FIELDS)
REFERENCE_TYPES = frozenset({"Link", "Table MultiSelect"})
FIELD_TYPES = frozenset(
	{"Data", "Small Text", "Text Editor", "Attach Image", "Date", "Int", "Check", *REFERENCE_TYPES}
)
CHANGEABLE_PROPERTIES = ("label", "reqd", "in_standard_filter")
FULL_ACCESS = {"read": 1, "write": 1, "create": 1, "delete": 1}


def slugify(text: str, separator: str = "-") -> str:
	"""`Café Menu!` becomes `cafe-menu`."""
	text = unicodedata.normalize("NFKD", text.lower())
	text = "".join(character for character in text if not unicodedata.combining(character))
	return re.sub(r"[^a-z0-9]+", separator, text).strip(separator)


def has_value(field) -> bool:
	"""A multi-reference has no column, but it holds the entries it links to."""
	return field.fieldtype == "Table MultiSelect" or field.fieldtype not in no_value_fields


class OwnedSchema:
	is_editable = True
	slug_field, published_field, title_field = "slug", "published", "title"

	def __init__(self, collection):
		self.collection = collection

	@property
	def name(self) -> str:
		return self.collection.name

	@property
	def fields(self) -> list:
		return [*map(frappe._dict, STANDARD_FIELDS), *self.collection.entry_fields]

	def get_entries(self, query: dict, ignore_permissions: bool = True) -> list[dict]:
		return select_entries(self, ignore_permissions=ignore_permissions, **query)

	def count_entries(self, filters=None, ignore_permissions: bool = True) -> int:
		return count_entries(self, filters, ignore_permissions)

	def get_titles(self, names: set[str], published_only: bool) -> dict[str, str]:
		return get_titles(self.name, names, published_only)

	def update_fields(self, add: list[dict], change: list[dict], remove: list[str], order: list[str]) -> None:
		"""One save of the collection. A removed field's values leave every entry in one statement."""
		removed = [self.pop_field(fieldname) for fieldname in remove]
		for row in change:
			self.change_field(row)
		rows = self.get_new_field_rows(add, taken=[row.fieldname for row in self.collection.entry_fields])
		for row in rows:
			self.collection.append("entry_fields", row)
		if order:
			added = {field.get("key"): row["fieldname"] for field, row in zip(add, rows, strict=True)}
			self.reorder_fields([added.get(name, name) for name in order])
		self.collection.save()
		for row in removed:
			remove_data_key(self.name, row.fieldname)

	def reorder_fields(self, order: list[str]) -> None:
		position = {fieldname: index for index, fieldname in enumerate(order)}
		self.collection.entry_fields.sort(key=lambda row: position.get(row.fieldname, -1))
		for index, row in enumerate(self.collection.entry_fields, start=1):
			row.idx = index

	def pop_field(self, fieldname: str):
		if fieldname in STANDARD_FIELDNAMES:
			frappe.throw(_("Every collection needs the field {0}.").format(fieldname))
		row = self.find_field(fieldname)
		self.collection.remove(row)
		return row

	def change_field(self, change: dict) -> None:
		refused = set(change) - {"fieldname", *CHANGEABLE_PROPERTIES}
		if refused:
			frappe.throw(
				_("Only the label, required and quick filter can change. To change more, add a new field.")
			)
		row = self.find_field(change.get("fieldname"))
		row.update({key: change[key] for key in CHANGEABLE_PROPERTIES if key in change})

	def find_field(self, fieldname: str | None):
		row = next((row for row in self.collection.entry_fields if row.fieldname == fieldname), None)
		if not row:
			frappe.throw(_("{0} has no field {1}.").format(self.name, fieldname))
		return row

	def delete(self) -> None:
		self.assert_unreferenced()
		delete_collection_entries(self.name)

	def assert_unreferenced(self) -> None:
		"""A reference to a deleted collection would refuse every save of the entries that hold it."""
		filters = {
			"options": self.name,
			"fieldtype": ["in", list(REFERENCE_TYPES)],
			"parent": ["!=", self.name],
		}
		holders = frappe.get_all(FIELD_DOCTYPE, filters=filters, pluck="parent", distinct=True)
		if holders:
			frappe.throw(_("Remove the fields that link to it first, in {0}.").format(", ".join(holders)))

	def get_new_field_rows(self, fields: list[dict], taken) -> list[dict]:
		# a page gives each listed entry its `url`, and an entry has Frappe's standard columns
		taken = {"url", *default_fields, *STANDARD_FIELDNAMES, *taken}
		rows = []
		for field in fields:
			row = self.get_new_field_row(field, taken)
			taken.add(row["fieldname"])
			rows.append(row)
		return rows

	def get_new_field_row(self, field: dict, taken: set) -> dict:
		label = (field.get("label") or "").strip()
		fieldname = slugify(label, "_")
		if not fieldname or fieldname in taken:
			frappe.throw(_('Pick another name for the field "{0}".').format(label))
		if field.get("fieldtype") not in FIELD_TYPES:
			frappe.throw(_("A collection cannot have a field of type {0}.").format(field.get("fieldtype")))
		row = {
			"label": label,
			"fieldname": fieldname,
			"fieldtype": field["fieldtype"],
			"reqd": field.get("reqd", 0),
			"in_standard_filter": field.get("in_standard_filter", int(field.get("fieldtype") == "Link")),
		}
		if row["fieldtype"] in REFERENCE_TYPES:
			row["options"] = self.get_link_target(field.get("options"), label)
		return row

	def get_link_target(self, collection: str | None, label: str) -> str:
		if not is_collection(collection):
			frappe.throw(_('Pick the collection that "{0}" links to.').format(label))
		return collection


class MappedSchema:
	"""An existing DocType. The app reads the chosen fields and never changes its records or fields."""

	is_editable = False

	def __init__(self, doctype: str, public_fieldnames: list[str], slug_field: str, published_field: str):
		self.doctype = doctype
		self.public_fieldnames = public_fieldnames
		self.slug_field, self.published_field = slug_field, published_field

	@property
	def name(self) -> str:
		return self.doctype

	@property
	def fields(self) -> list:
		meta = frappe.get_meta(self.doctype)
		return [field for field in meta.fields if field.fieldname in self.public_fieldnames]

	def get_entries(self, query: dict, ignore_permissions: bool = True) -> list[dict]:
		return (frappe.get_all if ignore_permissions else frappe.get_list)(self.doctype, **query)

	def count_entries(self, filters=None, ignore_permissions: bool = True) -> int:
		if ignore_permissions:
			return frappe.db.count(self.doctype, filters)
		from frappe.client import get_count

		return get_count(self.doctype, filters)

	def get_titles(self, names: set[str], published_only: bool) -> dict[str, str]:
		"""A record with an empty title shows its name."""
		filters = {"name": ["in", list(names)]}
		if published_only:
			filters[self.published_field] = 1
		fields = ["name", f"{self.title_field} as title"]
		rows = frappe.get_all(self.doctype, filters=filters, fields=fields)
		return {row.name: row.title or row.name for row in rows}

	@property
	def title_field(self) -> str:
		return frappe.get_meta(self.doctype).title_field or self.slug_field

	def validate(self) -> None:
		meta = frappe.get_meta(self.doctype)
		if (
			self.doctype in COLLECTION_DOCTYPES
			or is_collection(self.doctype)
			or meta.istable
			or meta.issingle
		):
			frappe.throw(_("{0} cannot be a collection.").format(self.doctype))
		unknown = set(self.public_fieldnames) - {field.fieldname for field in meta.fields if has_value(field)}
		if unknown:
			frappe.throw(_("{0} has no fields {1}.").format(self.doctype, ", ".join(sorted(unknown))))
		self.validate_slug_field(meta)
		published = meta.get_field(self.published_field) if self.published_field else None
		if self.published_field and (not published or published.fieldtype != "Check"):
			frappe.throw(_("The published field must be a checkbox."))

	def validate_slug_field(self, meta) -> None:
		field = meta.get_field(self.slug_field)
		if self.slug_field != "name" and not (field and field.unique):
			frappe.throw(_("The slug field must be unique. Pick another, or use name."))

	def add_published_field(self) -> None:
		"""A Custom Field, which Frappe keeps through the other app's updates."""
		frappe.get_doc(
			{
				"doctype": "Custom Field",
				"dt": self.doctype,
				"fieldname": PUBLISHED_CUSTOM_FIELD,
				"label": "Published",
				"fieldtype": "Check",
				"default": "0",
			}
		).insert(ignore_permissions=True)
		self.published_field = PUBLISHED_CUSTOM_FIELD

	def update_fields(self, *args) -> None:
		frappe.throw(_("Change the fields of {0} in Desk.").format(self.doctype))

	def delete(self) -> None:
		"""The records stay. Only the published field the app added goes."""
		name = frappe.db.get_value("Custom Field", {"dt": self.doctype, "fieldname": PUBLISHED_CUSTOM_FIELD})
		if self.published_field == PUBLISHED_CUSTOM_FIELD and name:
			frappe.delete_doc("Custom Field", name, ignore_permissions=True)
