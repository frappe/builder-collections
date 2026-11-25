"""Finds collections in both of their DocTypes, so callers never name a table.

An owned collection is named `Collection <label>`, and a mapped one by the DocType that holds its
entries. A name is never in both tables.
"""

import frappe
from frappe import _

COLLECTION_DOCTYPE = "Builder Collection"
MAPPED_COLLECTION_DOCTYPE = "Builder Mapped Collection"
COLLECTION_DOCTYPES = (COLLECTION_DOCTYPE, MAPPED_COLLECTION_DOCTYPE)
# every owned collection keeps its entries here, and its fields as rows of the collection
ENTRY_DOCTYPE = "Builder Collection Entry"
FIELD_DOCTYPE = "Builder Collection Field"
IMPORT_DOCTYPE = "Builder Collection Import"
LIST_FIELDS = ("name", "label", "url", "template_page")


def get_collection_doctype(name: str) -> str | None:
	return next((doctype for doctype in COLLECTION_DOCTYPES if frappe.db.exists(doctype, name)), None)


def is_collection(name: str | None) -> bool:
	return bool(name and get_collection_doctype(name))


def get_collection(name: str):
	"""A collection the user can read."""
	doctype = get_collection_doctype(name)
	if not doctype:
		raise frappe.DoesNotExistError(_("{0} is not a collection.").format(name))
	collection = frappe.get_doc(doctype, name)
	collection.check_permission("read")
	return collection


def get_cached_collection(name: str | None):
	"""A collection for a page read, which goes past permissions. None for a name that is not a collection."""
	doctype = get_collection_doctype(name) if name else None
	return frappe.get_cached_doc(doctype, name) if doctype else None


def get_collections() -> list[dict]:
	"""The collections this user can read, by label. Each row's `doctype` tells owned from mapped."""
	rows = [
		{**row, "doctype": doctype}
		for doctype in COLLECTION_DOCTYPES
		for row in frappe.get_list(doctype, fields=LIST_FIELDS)
	]
	return sorted(rows, key=lambda row: row["label"].lower())


def find_collection(page) -> frappe._dict | None:
	"""The `doctype`, `name`, and `label` of the collection whose template page this is."""
	for doctype in COLLECTION_DOCTYPES:
		found = frappe.db.get_value(doctype, {"template_page": page.name}, ["name", "label"], as_dict=True)
		if found:
			return found.update(doctype=doctype)
	return None


def get_collection_for_page(page):
	found = find_collection(page)
	return get_cached_collection(found.name) if found else None
