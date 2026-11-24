"""Whitelisted methods for a collection's entries in the dashboard, with the user's permissions.

An owned collection's entries are rows of `Builder Collection Entry`. The list, count and reference
methods also take a mapped collection, and read its DocType through Frappe, as Desk does.
The list and count take `doctype` for the collection, as Frappe's list resource names it.
"""

import csv
import io

import frappe
from frappe import _
from frappe.utils.csvutils import build_csv_response

from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	get_entry_doc,
	new_entry,
)
from builder_collections.collections import registry
from builder_collections.collections.registry import ENTRY_DOCTYPE, get_collection_doctype
from builder_collections.collections.schema import STANDARD_FIELDS, slugify

LISTED = frozenset({"title", "slug", "published"})
# keys of an entry that the server sets, so a save ignores them
SERVER_KEYS = frozenset({"name", "doctype", "creation", "modified", "owner", "modified_by"})
COLUMN_LABELS = {
	"name": "ID",
	"modified": "Last Updated On",
	"creation": "Created On",
	"owner": "Created By",
	"modified_by": "Last Updated By",
}
MAX_IMPORT_ROWS = 1000
REFERENCE_PICK_LIMIT = 500


def get_owned_collection(name: str):
	collection = registry.get_collection(name)
	if collection.is_mapped:
		frappe.throw(_("{0} is mapped, so its records are edited in Desk.").format(collection.label))
	return collection


@frappe.whitelist()
def get_entry_meta(collection: str) -> dict:
	"""The collection's fields as Frappe's `getdoctype` gives a DocType's, for the list view's columns,
	filters and sort. A multi-reference is left out: a list can neither show nor filter it.
	A reference searches `Builder Collection Entry`, as no DocType holds one collection's entries."""
	owned = get_owned_collection(collection)
	fields = [
		{**field, "in_list_view": int(field["fieldname"] in LISTED), "options": None}
		for field in STANDARD_FIELDS
	]
	for row in owned.entry_fields:
		if row.fieldtype == "Table MultiSelect":
			continue
		options = row.options
		if row.fieldtype == "Link" and get_collection_doctype(options) == registry.COLLECTION_DOCTYPE:
			options = ENTRY_DOCTYPE
		keys = ("fieldname", "label", "fieldtype", "reqd", "in_standard_filter")
		fields.append({**{key: row.get(key) for key in keys}, "options": options, "in_list_view": 0})
	permissions = [row.as_dict(no_default_fields=True) for row in frappe.get_meta(ENTRY_DOCTYPE).permissions]
	meta = {"name": owned.name, "title_field": "title", "fields": fields, "permissions": permissions}
	return {"docs": [meta]}


@frappe.whitelist()
def get_entries(
	doctype: str,
	fields: list[str] | None = None,
	filters: list | dict | None = None,
	order_by: str | None = None,
	start: int = 0,
	limit: int = 20,
) -> list[dict]:
	"""A page of the entries list, as `frappe.client.get_list` gives a DocType's records."""
	query = {
		"fields": fields or ["name"],
		"filters": filters,
		"order_by": order_by,
		"start": start,
		"page_length": limit,
	}
	return registry.get_collection(doctype).schema.get_entries(query, ignore_permissions=False)


@frappe.whitelist()
def get_entry_count(doctype: str, filters: list | dict | None = None) -> int:
	return registry.get_collection(doctype).schema.count_entries(filters, ignore_permissions=False)


@frappe.whitelist()
def get_entry(collection: str, name: str) -> dict:
	return get_entry_doc(get_owned_collection(collection), name).as_entry()


@frappe.whitelist(methods=["POST"])
def save_entry(collection: str, entry: dict) -> dict:
	"""A new entry when `entry` has no name. A `modified` older than the saved entry's is refused, as in Desk."""
	owned = get_owned_collection(collection)
	values = {key: value for key, value in entry.items() if key not in SERVER_KEYS}
	if not entry.get("name"):
		return new_entry(owned, values).as_entry()
	doc = get_entry_doc(owned, entry["name"], "write")
	doc.set_values(values)
	if entry.get("modified"):
		doc.modified = entry["modified"]
	doc.save()
	return doc.as_entry()


@frappe.whitelist(methods=["POST"])
def delete_entries(collection: str, names: list[str]) -> None:
	owned = get_owned_collection(collection)
	for name in names:
		get_entry_doc(owned, name, "delete").delete()


@frappe.whitelist(methods=["POST"])
def update_entries(collection: str, names: list[str], values: dict) -> None:
	"""Desk's Bulk Edit: the same values on every entry in `names`."""
	owned = get_owned_collection(collection)
	for name in names:
		doc = get_entry_doc(owned, name, "write")
		doc.set_values(values)
		doc.save()


@frappe.whitelist()
def export_entries(collection: str, fields: str | list[str], names: str | list[str]) -> None:
	"""Desk's Export: a CSV of the entries in `names`, with a column for each of `fields`. The browser
	opens it as a link, so the lists can come as JSON text."""
	owned = get_owned_collection(collection)
	fields, names = frappe.parse_json(fields), frappe.parse_json(names)
	labels = {**{field.fieldname: field.label for field in owned.schema.fields}, **COLUMN_LABELS}
	query = {"fields": fields, "filters": [["name", "in", names]], "page_length": max(len(names), 1)}
	entries = owned.schema.get_entries(query, ignore_permissions=False)
	rows = [[to_csv_value(entry.get(field)) for field in fields] for entry in entries]
	build_csv_response([[labels.get(field, field) for field in fields], *rows], owned.label)


def to_csv_value(value):
	return ", ".join(value) if isinstance(value, list) else value


@frappe.whitelist(methods=["POST"])
def import_entries(collection: str, content: str) -> dict:
	"""One new entry for each row of a CSV whose first row names the fields, by label or fieldname.
	Each row saves on its own, so a refused row leaves the others. An ID column is left out."""
	owned = get_owned_collection(collection)
	header, *rows = list(csv.reader(io.StringIO(content))) or [[]]
	if len(rows) > MAX_IMPORT_ROWS:
		frappe.throw(_("Import up to {0} rows at a time.").format(MAX_IMPORT_ROWS))
	keys = get_import_keys(owned, header)
	imported, failed = 0, []
	for number, row in enumerate(rows, start=2):
		values = {key: value for key, value in zip(keys, row, strict=False) if key}
		values.setdefault("slug", slugify(values.get("title") or ""))
		try:
			import_row(owned, values)
			imported += 1
		except frappe.ValidationError as error:
			failed.append({"row": number, "message": str(error)})
	frappe.clear_messages()
	return {"imported": imported, "failed": failed}


def import_row(collection, values: dict) -> None:
	frappe.db.savepoint("import_entry")
	try:
		new_entry(collection, values)
	except frappe.ValidationError:
		frappe.db.rollback(save_point="import_entry")
		raise


def get_import_keys(collection, header: list[str]) -> list[str | None]:
	"""The fieldname of each column. None for a column that names no field."""
	by_name = {}
	for field in collection.schema.fields:
		by_name[field.fieldname.lower()] = field.fieldname
		by_name[field.label.lower()] = field.fieldname
	return [by_name.get(column.strip().lower()) for column in header]


@frappe.whitelist()
def get_reference_entries(collection: str) -> list[dict]:
	"""The newest entries a reference can pick. An owned collection gives titles, a mapped one names."""
	target = registry.get_collection(collection)
	fields = ["name"] if target.is_mapped else ["name", "title"]
	query = {"fields": fields, "order_by": "modified desc", "page_length": REFERENCE_PICK_LIMIT}
	return target.schema.get_entries(query, ignore_permissions=False)


@frappe.whitelist()
def get_entry_titles(collection: str, names: list[str]) -> dict[str, str]:
	"""The titles of the entries a list's references hold, by name."""
	owned = get_owned_collection(collection)
	query = {
		"fields": ["name", "title"],
		"filters": [["name", "in", names]],
		"page_length": max(len(names), 1),
	}
	return {row["name"]: row["title"] for row in owned.schema.get_entries(query, ignore_permissions=False)}
