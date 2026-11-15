"""Finds collections in both of their DocTypes, so callers never name a table.

A collection is named by the DocType that holds its entries. That name is never in both tables.
"""

import frappe
from frappe import _

COLLECTION_DOCTYPE = "CMS Collection"
MAPPED_COLLECTION_DOCTYPE = "CMS Mapped Collection"
COLLECTION_DOCTYPES = (COLLECTION_DOCTYPE, MAPPED_COLLECTION_DOCTYPE)
ENTRY_DOCTYPES_CACHE_KEY = "builder_cms:entry_doctypes"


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


def get_collections() -> list:
	"""The collections this user can read, by label."""
	collections = [
		frappe.get_doc(doctype, name)
		for doctype in COLLECTION_DOCTYPES
		for name in frappe.get_list(doctype, pluck="name")
	]
	return sorted(collections, key=lambda collection: collection.label.lower())


def find_collection(page) -> frappe._dict | None:
	"""The `doctype`, `name`, and `label` of the collection whose template page this is."""
	for doctype in COLLECTION_DOCTYPES:
		found = frappe.db.get_value(doctype, {"template_page": page.name}, ["name", "label"], as_dict=True)
		if found:
			return found.update(doctype=doctype)
	return None


def get_collection_for_page(page):
	found = find_collection(page)
	return frappe.get_cached_doc(found.doctype, found.name) if found else None


def get_entry_doctypes() -> set[str]:
	return frappe.cache.get_value(
		ENTRY_DOCTYPES_CACHE_KEY,
		generator=lambda: {
			name for doctype in COLLECTION_DOCTYPES for name in frappe.get_all(doctype, pluck="name")
		},
	)


def forget_entry_doctypes() -> None:
	frappe.cache.delete_value(ENTRY_DOCTYPES_CACHE_KEY)
