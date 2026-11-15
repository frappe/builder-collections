"""The data a template page gets through Builder's `builder_page_data` hook. Bindings read `builder_cms.entry.<field>`."""

import frappe
from frappe import _

from builder_cms.collections.page_entries import query_page_entries
from builder_cms.collections.registry import get_collection_for_page


def get_page_data(page) -> dict | None:
	collection = get_collection_for_page(page)
	if not collection:
		return None
	in_editor = is_editor_request()
	slug = frappe.form_dict.get("slug")
	entries = get_entries(collection, slug, in_editor)
	if not entries and not in_editor:
		raise frappe.PageDoesNotExistError(_("No entry at this address."))
	return {"entry": entries[0] if entries else {}}


def get_entries(collection, slug: str | None, in_editor: bool) -> list[dict]:
	"""In the editor, a page with no slug yet shows the newest entry, so the canvas has data."""
	if not slug and not in_editor:
		return []
	fields = [field["fieldname"] for field in collection.fields]
	filters = {"slug": slug} if slug else None
	return query_page_entries(
		collection.schema, fields=fields, filters=filters, page_length=1, include_drafts=in_editor
	)


def is_editor_request() -> bool:
	"""Builder sets `for_preview` for the Preview and thumbnails. The canvas asks through `get_page_data`.

	Both paths check read permission on the Builder Page, so drafts stay with editors.
	"""
	request = getattr(frappe.local, "request", None)
	return bool(getattr(request, "for_preview", False)) or frappe.form_dict.get("method") == "get_page_data"
