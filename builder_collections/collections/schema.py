"""The DocType behind a collection. An owned schema makes and changes it. A mapped schema only reads it."""

import re
import unicodedata

import frappe
from frappe import _
from frappe.model import no_value_fields
from frappe.utils import get_table_name

from builder_collections.collections.registry import COLLECTION_DOCTYPES, is_collection

MODULE = "Builder Collections"
PREFIX = "Collection "
PUBLISHED_CUSTOM_FIELD = "collection_published"

# Desk and the collection list show the title, not the hash name
LIST_SETTINGS = {"title_field": "title", "show_title_field_in_link": 1}
LISTED = {"in_list_view": 1, "in_standard_filter": 1}
STANDARD_FIELDS = (
	{"fieldname": "title", "label": "Title", "fieldtype": "Data", "reqd": 1, **LISTED},
	{"fieldname": "slug", "label": "Slug", "fieldtype": "Data", "reqd": 1, "unique": 1, "in_list_view": 1},
	{"fieldname": "published", "label": "Published", "fieldtype": "Check", "default": "0", "in_list_view": 1},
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


def drop_doctype(doctype: str) -> None:
	"""Frappe keeps the table of a deleted custom DocType, so this drops it too."""
	frappe.delete_doc("DocType", doctype, ignore_permissions=True)
	frappe.db.sql_ddl(f"DROP TABLE IF EXISTS `{get_table_name(doctype)}`")


class OwnedSchema:
	is_editable = True
	slug_field, published_field, title_field = "slug", "published", "title"

	def __init__(self, doctype: str):
		self.doctype = doctype

	@property
	def fields(self) -> list:
		return [
			field for field in frappe.get_meta(self.doctype).fields if field.fieldname and has_value(field)
		]

	def create(self, fields: list[dict], roles: list[str]) -> None:
		rows = self.get_new_field_rows(fields, taken=())
		self.make_reference_tables(rows)
		frappe.get_doc(
			{
				"doctype": "DocType",
				"name": self.doctype,
				"module": MODULE,
				"custom": 1,
				"autoname": "hash",
				**LIST_SETTINGS,
				"fields": [*STANDARD_FIELDS, *rows],
				"permissions": [{"role": role, **FULL_ACCESS} for role in roles],
			}
		).insert(ignore_permissions=True)

	def update_fields(self, add: list[dict], change: list[dict], remove: list[str], order: list[str]) -> None:
		document = frappe.get_doc("DocType", self.doctype)
		removed = [self.pop_field(document, fieldname) for fieldname in remove]
		for row in change:
			self.change_field(document, row)
		rows = self.get_new_field_rows(add, taken=[row.fieldname for row in document.fields])
		self.make_reference_tables(rows)
		for row in rows:
			document.append("fields", row)
		if order:
			added = {field.get("key"): row["fieldname"] for field, row in zip(add, rows, strict=True)}
			self.reorder_fields(document, [added.get(name, name) for name in order])
		document.save(ignore_permissions=True)
		for row in removed:
			self.drop_field_data(row)

	def reorder_fields(self, document, order: list[str]) -> None:
		"""Fields `order` leaves out, such as the standard ones, stay first."""
		position = {fieldname: index for index, fieldname in enumerate(order)}
		document.fields.sort(key=lambda row: position.get(row.fieldname, -1))
		for index, row in enumerate(document.fields, start=1):
			row.idx = index

	def pop_field(self, document, fieldname: str):
		if fieldname in STANDARD_FIELDNAMES:
			frappe.throw(_("Every collection needs the field {0}.").format(fieldname))
		row = self.find_field(document, fieldname)
		document.remove(row)
		return row

	def change_field(self, document, change: dict) -> None:
		refused = set(change) - {"fieldname", *CHANGEABLE_PROPERTIES}
		if refused:
			frappe.throw(
				_(
					"Only the label, the required flag and the quick filter can change. Remove the field and add it again."
				)
			)
		row = self.find_field(document, change.get("fieldname"))
		row.update({key: change[key] for key in CHANGEABLE_PROPERTIES if key in change})

	def find_field(self, document, fieldname: str | None):
		row = next((row for row in document.fields if row.fieldname == fieldname), None)
		if not row:
			frappe.throw(_("{0} has no field {1}.").format(self.doctype, fieldname))
		return row

	def drop_field_data(self, row) -> None:
		if row.fieldtype == "Table MultiSelect":
			drop_doctype(row.options)
		elif frappe.db.has_column(self.doctype, row.fieldname):
			frappe.db.drop_columns(self.doctype, [row.fieldname])

	def set_roles(self, roles: list[str]) -> None:
		document = frappe.get_doc("DocType", self.doctype)
		if sorted(row.role for row in document.permissions) == sorted(roles):
			return
		document.permissions = []
		for role in roles:
			document.append("permissions", {"role": role, **FULL_ACCESS})
		document.save(ignore_permissions=True)

	def delete(self) -> None:
		tables = [field.options for field in self.fields if field.fieldtype == "Table MultiSelect"]
		self.assert_unreferenced(ignored=tables)
		drop_doctype(self.doctype)
		for table in tables:
			drop_doctype(table)

	def assert_unreferenced(self, ignored: list[str]) -> None:
		"""A Link to a dropped DocType breaks every save of the DocType that holds it."""
		holders = frappe.get_all(
			"DocField",
			filters={
				"fieldtype": "Link",
				"options": self.doctype,
				"parent": ["not in", [self.doctype, *ignored]],
			},
			pluck="parent",
			distinct=True,
		)
		if holders:
			frappe.throw(_("Remove the fields that link to it first, in {0}.").format(", ".join(holders)))

	def get_new_field_rows(self, fields: list[dict], taken) -> list[dict]:
		# a page gives each listed entry its `url`, so no field may take the name
		taken = {"name", "url", *STANDARD_FIELDNAMES, *taken}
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

	def make_reference_tables(self, rows: list[dict]) -> None:
		for row in rows:
			if row["fieldtype"] == "Table MultiSelect":
				row["options"] = self.make_reference_table(row["fieldname"], row["options"])

	def make_reference_table(self, fieldname: str, links_to: str) -> str:
		"""A multi-reference stores its entries in a child DocType, such as `Collection Blog Post Tags`, with one Link."""
		name = f"{self.doctype} {fieldname.replace('_', ' ').title()}"
		if frappe.db.exists("DocType", name):
			frappe.throw(_("A DocType called {0} already exists.").format(name))
		link = {"fieldname": "entry", "label": "Entry", "fieldtype": "Link", "options": links_to, "reqd": 1}
		frappe.get_doc(
			{
				"doctype": "DocType",
				"name": name,
				"module": MODULE,
				"custom": 1,
				"istable": 1,
				"fields": [link],
			}
		).insert(ignore_permissions=True)
		return name


class MappedSchema:
	"""An existing DocType. The app reads the chosen fields and never changes its records or fields."""

	is_editable = False

	def __init__(self, doctype: str, public_fieldnames: list[str], slug_field: str, published_field: str):
		self.doctype = doctype
		self.public_fieldnames = public_fieldnames
		self.slug_field, self.published_field = slug_field, published_field

	@property
	def fields(self) -> list:
		meta = frappe.get_meta(self.doctype)
		return [field for field in meta.fields if field.fieldname in self.public_fieldnames]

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
			frappe.throw(
				_("The slug field must be unique, so each URL finds one record. Pick another or use name.")
			)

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
