"""Whitelisted methods for a collection's entries in the dashboard, with the user's permissions.

An owned collection's entries are rows of `Builder Collection Entry`. The list, count and reference
methods also take a mapped collection, and read its DocType through Frappe, as Desk does.
The list and count take `doctype` for the collection, as Frappe's list resource names it.
"""

import frappe
from frappe import _
from frappe.desk.search import search_link as frappe_search_link
from frappe.utils.csvutils import build_csv_response

from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	get_entry_doc,
	new_entry,
)
from builder_collections.collections import registry
from builder_collections.collections.registry import ENTRY_DOCTYPE, get_collection_doctype
from builder_collections.collections.schema import PREFIX, STANDARD_FIELDS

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
REFERENCE_PICK_LIMIT = 500


def get_owned_collection(name: str):
	collection = registry.get_collection(name)
	if collection.is_mapped:
		frappe.throw(_("{0} is mapped. Edit its records in Desk.").format(collection.label))
	return collection


@frappe.whitelist()
def get_entry_meta(collection: str) -> dict:
	"""The collection's fields as Frappe's `getdoctype` gives a DocType's, for the list view's columns,
	filters and sort. A multi-reference is left out: a list can neither show nor filter it."""
	owned = get_owned_collection(collection)
	fields = [
		{**field, "in_list_view": int(field["fieldname"] in LISTED), "options": None}
		for field in STANDARD_FIELDS
	]
	for row in owned.entry_fields:
		if row.fieldtype == "Table MultiSelect":
			continue
		# a reference names its collection, which search_link below searches
		keys = ("fieldname", "label", "fieldtype", "reqd", "in_standard_filter", "options")
		fields.append({**{key: row.get(key) for key in keys}, "in_list_view": 0})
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


# TODO: move upstream, to Frappe's @framework/ui. Its filter pickers send search_link only a DocType and
# the typed text, and drop a Link field's link_filters. All owned collections share one table, so a
# reference cannot search its own collection's entries that way. Once the pickers pass link_filters
# on, give a reference `options: Builder Collection Entry` with `link_filters` on the collection, and
# remove this method and its override_whitelisted_methods hook. Frappe keeps only the last override of
# a method, so another app that overrides search_link would replace this one.
@frappe.whitelist()
def search_link(
	doctype: str,
	txt: str,
	query: str | None = None,
	filters: str | dict | list | None = None,
	page_length: int = 10,
	searchfield: str | None = None,
	reference_doctype: str | None = None,
	ignore_user_permissions: bool = False,
	link_fieldname: str | None = None,
	start: int = 0,
	include_image: bool = False,
) -> list[dict]:
	"""Frappe's search_link, which also takes an owned collection's name as the DocType and searches its
	entries by title. Every other search goes to Frappe unchanged."""
	if not (doctype.startswith(PREFIX) and get_collection_doctype(doctype) == registry.COLLECTION_DOCTYPE):
		return frappe_search_link(
			doctype,
			txt,
			query,
			filters,
			page_length,
			searchfield,
			reference_doctype,
			ignore_user_permissions,
			link_fieldname=link_fieldname,
			start=start,
			include_image=include_image,
		)
	rows = frappe.get_list(
		ENTRY_DOCTYPE,
		filters={"collection": doctype},
		or_filters=[["title", "like", f"%{txt}%"], ["name", "like", f"%{txt}%"]],
		fields=["name", "title"],
		order_by="title asc",
		start=start,
		page_length=page_length,
	)
	return [{"value": row.name, "label": row.title, "description": ""} for row in rows]
