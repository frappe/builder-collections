"""Pages cache their HTML, and Frappe caches 404 URLs. An entry change must clear both, wherever it is saved."""

import frappe
from frappe.website.utils import clear_cache

from builder_cms.collections.schema import COLLECTION_DOCTYPE

CACHE_KEY = "builder_cms:collection_doctypes"


def get_collection_doctypes() -> set[str]:
	return frappe.cache.get_value(
		CACHE_KEY, generator=lambda: set(frappe.get_all(COLLECTION_DOCTYPE, pluck="name"))
	)


def forget_collection_doctypes() -> None:
	frappe.cache.delete_value(CACHE_KEY)


def clear_entry_pages(doc, method: str | None = None) -> None:
	"""A `*` hook: entries change in the CMS, in Desk, and through the REST API."""
	if doc.doctype in get_collection_doctypes():
		clear_cache()
