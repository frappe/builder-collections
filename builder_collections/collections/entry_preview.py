"""A collection's template page, rendered with an entry as it stands in the form, before Save."""

import frappe
from builder.builder.doctype.builder_page.builder_page import BuilderPageRenderer
from frappe import _

from builder_collections.collections.page_entries import flatten_multi_references, show_reference_titles

PREVIEW_FLAG = "builder_collections_preview_entry"


def get_entry_preview_html(collection, entry: dict):
	page = collection.template_page
	if not page or not frappe.has_permission("Builder Page", "read", page):
		frappe.throw(_("You cannot preview this collection's page."), frappe.PermissionError)
	frappe.flags[PREVIEW_FLAG] = get_preview_entry(collection, entry)
	# Builder quotes every request argument into the page's query string, and the entry is a dict.
	# The page gets the arguments its own address would give. A new entry has no slug yet
	frappe.local.form_dict = frappe._dict(slug=entry.get("slug") or "")
	return render_page_preview(page)


def get_preview_entry(collection, entry: dict) -> frappe._dict:
	"""The entry in the shape a page reads, as `query_page_entries` gives it."""
	keys = ("name", "title", "slug", "published", "modified", *collection.fieldnames)
	shaped = frappe._dict({key: entry.get(key) for key in keys})
	flatten_multi_references(collection.schema, [shaped], collection.fieldnames)
	show_reference_titles(collection.schema, [shaped], collection.fieldnames, include_drafts=True)
	return shaped


def render_page_preview(page: str):
	"""Builder's preview render, without the thumbnail it queues, as this runs while the user types."""
	frappe.local.request.for_preview = True
	renderer = BuilderPageRenderer(path="")
	renderer.docname = page
	renderer.doctype = "Builder Page"
	frappe.local.no_cache = 1
	renderer.init_context()
	return renderer.render()
