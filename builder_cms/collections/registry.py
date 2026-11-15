"""Finds collections, so callers never name the table or repeat its permission check.

A collection is named by the DocType that holds its entries.
"""

import frappe
from frappe import _

COLLECTION_DOCTYPE = "CMS Collection"


def is_collection(name: str | None) -> bool:
	return bool(name and frappe.db.exists(COLLECTION_DOCTYPE, name))


def get_collection(name: str):
	"""A collection the user can read."""
	if not is_collection(name):
		raise frappe.DoesNotExistError(_("{0} is not a collection.").format(name))
	collection = frappe.get_doc(COLLECTION_DOCTYPE, name)
	collection.check_permission("read")
	return collection


def get_collections() -> list:
	"""The collections this user can read, by label."""
	names = frappe.get_list(COLLECTION_DOCTYPE, pluck="name", order_by="label asc")
	return [frappe.get_doc(COLLECTION_DOCTYPE, name) for name in names]


def find_collection(page) -> frappe._dict | None:
	"""The `name` and `label` of the collection whose template page this is."""
	return frappe.db.get_value(
		COLLECTION_DOCTYPE, {"template_page": page.name}, ["name", "label"], as_dict=True
	)


def get_collection_for_page(page):
	found = find_collection(page)
	return frappe.get_cached_doc(COLLECTION_DOCTYPE, found.name) if found else None
