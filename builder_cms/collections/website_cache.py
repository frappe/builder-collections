"""Pages cache their HTML, and Frappe caches 404 URLs. An entry change must clear both, wherever it is saved."""

import frappe
from frappe.website.utils import clear_cache

from builder_cms.collections.registry import get_entry_doctypes


def clear_entry_pages(doc, method: str | None = None) -> None:
	"""A `*` hook: entries change in the CMS, in Desk, and through the REST API.

	A migrate or an install clears every cache when it ends, and its tables may not exist yet.
	"""
	if frappe.flags.in_migrate or frappe.flags.in_install:
		return
	if doc.doctype in get_entry_doctypes():
		clear_cache()
