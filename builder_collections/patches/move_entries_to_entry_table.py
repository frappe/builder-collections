"""Moves each owned collection made before `Builder Collection Entry` into it. The DocType's fields
become the collection's field rows, and its records become entries with the same names, so
references stay valid. The old DocTypes and tables stay until a later release drops them.

Safe to run again: a collection that has field rows keeps them, and a moved entry is left alone.
"""

from collections import defaultdict

import frappe
from frappe import _

from builder_collections.collections.access import sync_all_collections
from builder_collections.collections.entry_data import clean_data
from builder_collections.collections.references import MultiReference, get_links_to, is_reference_table
from builder_collections.collections.registry import COLLECTION_DOCTYPE, ENTRY_DOCTYPE
from builder_collections.collections.schema import STANDARD_FIELDNAMES, has_value

KEPT_COLUMNS = ("name", "title", "slug", "published", "owner", "creation", "modified", "modified_by")


def execute():
	for name in frappe.get_all(COLLECTION_DOCTYPE, pluck="name"):
		if frappe.db.exists("DocType", name):
			move_collection(frappe.get_doc(COLLECTION_DOCTYPE, name))
	sync_all_collections()


def move_collection(collection) -> None:
	fields = [
		field
		for field in frappe.get_meta(collection.name).fields
		if field.fieldname and field.fieldname not in STANDARD_FIELDNAMES and has_value(field)
	]
	if not collection.entry_fields:
		for field in fields:
			collection.append("entry_fields", to_field_row(field))
		collection.save(ignore_permissions=True)
	move_entries(collection, fields)


def to_field_row(field) -> dict:
	keys = ("fieldname", "label", "fieldtype", "reqd", "in_standard_filter")
	return {**{key: field.get(key) for key in keys}, "options": get_links_to(field)}


def move_entries(collection, fields: list) -> None:
	records = frappe.get_all(collection.name, fields=["*"], order_by="creation asc")
	moved = dict(
		frappe.get_all(
			ENTRY_DOCTYPE,
			filters={"name": ["in", [record.name for record in records] or [""]]},
			fields=["name", "collection"],
			as_list=True,
		)
	)
	lists = get_list_values(collection.name, fields, [record.name for record in records])
	for record in records:
		if record.name in moved:
			assert_same_collection(collection.name, record.name, moved[record.name])
			continue
		data = {
			field.fieldname: record.get(field.fieldname) for field in fields if not is_reference_table(field)
		}
		data.update(lists[record.name])
		entry = frappe.get_doc(
			{"doctype": ENTRY_DOCTYPE, "collection": collection.name, "data": clean_data(collection, data)}
		)
		entry.update({key: record.get(key) for key in KEPT_COLUMNS})
		# the values are moved as they are, without the checks of a new save
		entry.db_insert()


def assert_same_collection(collection: str, name: str, holder: str) -> None:
	if holder != collection:
		frappe.throw(
			_("{0} cannot move entry {1}: {2} has an entry with that name.").format(collection, name, holder)
		)


def get_list_values(collection: str, fields: list, names: list[str]) -> dict[str, dict[str, list[str]]]:
	"""Each record's multi-references, as lists of entry names, by record name."""
	values = defaultdict(dict)
	for field in fields:
		if not is_reference_table(field):
			continue
		reference = MultiReference(field)
		link = reference.link_field.fieldname
		rows = frappe.get_all(
			reference.doctype,
			filters={
				"parenttype": collection,
				"parentfield": field.fieldname,
				"parent": ["in", names or [""]],
			},
			fields=["parent", link],
			order_by="idx asc",
		)
		for row in rows:
			values[row.parent].setdefault(field.fieldname, []).append(row[link])
	return values
