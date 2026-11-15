"""The Builder Page that shows one entry of a collection. The collection makes it and is the only writer of its route."""

import frappe
from frappe import _

from builder_cms.collections.schema import COLLECTION_DOCTYPE

PAGE_DOCTYPE = "Builder Page"


def get_route(url: str) -> str:
	return f"{url.strip('/')}/:slug"


def make_template_page(label: str, url: str) -> str:
	"""Starts unpublished, so entries get live addresses only after someone publishes it."""
	page = frappe.new_doc(PAGE_DOCTYPE, page_title=label, route=get_route(url), published=0)
	page.flags.changed_by_collection = True
	page.insert(ignore_permissions=True)
	return page.name


def move_template_page(name: str, url: str) -> None:
	page = frappe.get_doc(PAGE_DOCTYPE, name)
	page.route = get_route(url)
	page.flags.changed_by_collection = True
	page.save(ignore_permissions=True)


def delete_template_page(name: str) -> None:
	page = frappe.get_doc(PAGE_DOCTYPE, name)
	page.flags.changed_by_collection = True
	page.delete(ignore_permissions=True)


def find_collection(page) -> frappe._dict | None:
	"""The `name` and `label` of the collection whose template page this is."""
	return frappe.db.get_value(
		COLLECTION_DOCTYPE, {"template_page": page.name}, ["name", "label"], as_dict=True
	)


def guard_route(page, method: str | None = None) -> None:
	"""A `Builder Page` validate hook."""
	if page.flags.changed_by_collection or page.is_new() or not page.has_value_changed("route"):
		return
	if collection := find_collection(page):
		message = _("This page shows the entries of {0}. Change its URL in the collection.")
		frappe.throw(message.format(collection.label))


def guard_delete(page, method: str | None = None) -> None:
	"""A `Builder Page` on_trash hook."""
	if page.flags.changed_by_collection:
		return
	if collection := find_collection(page):
		message = _("This page shows the entries of {0}. Delete the collection instead.")
		frappe.throw(message.format(collection.label))
