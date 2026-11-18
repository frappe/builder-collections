"""The data a page gets through Builder's `builder_page_data` hook.

A template page gets its entry, which bindings read as `builder_cms.entry.<field>`. Any page with a
Collection List gets each list's entries, which its repeater reads as `builder_cms.lists.<key>`.
"""

import re

import frappe
from frappe import _
from frappe.utils import cint

from builder_cms.collections.entry_preview import PREVIEW_FLAG
from builder_cms.collections.page_entries import query_page_entries
from builder_cms.collections.registry import get_collection_doctype, get_collection_for_page

LIST_PREFIX = "builder_cms.lists."
LIST_KEY = re.compile(r"builder_cms\.lists\.(\w+)")


def get_page_data(page) -> dict | None:
	in_editor = is_editor_request()
	data = {}
	if collection := get_collection_for_page(page):
		data["entry"] = get_page_entry(collection, in_editor)
	if entry_lists := get_entry_lists(page, in_editor):
		data["lists"] = entry_lists
	return data or None


def get_page_entry(collection, in_editor: bool) -> dict:
	# the entry form's preview gives the entry as it stands, before Save
	if preview := frappe.flags.get(PREVIEW_FLAG):
		return preview
	entries = get_entries(collection, frappe.form_dict.get("slug"), in_editor)
	if not entries and not in_editor:
		raise frappe.PageDoesNotExistError(_("No entry at this address."))
	return entries[0] if entries else {}


def get_entries(collection, slug: str | None, in_editor: bool) -> list[dict]:
	"""In the editor, a page with no slug yet shows the newest entry, so the canvas has data."""
	if not slug and not in_editor:
		return []
	fields = [field["fieldname"] for field in collection.fields]
	filters = {"slug": slug} if slug else None
	return query_page_entries(
		collection.schema, fields=fields, filters=filters, page_length=1, include_drafts=in_editor
	)


def get_entry_lists(page, in_editor: bool) -> dict[str, list[dict]]:
	"""The editor reads the draft, so the canvas shows the lists as they are being built."""
	blocks = (page.draft_blocks if in_editor else None) or page.blocks
	if LIST_PREFIX not in (blocks or ""):
		return {}
	return {
		key: get_list_entries(options, in_editor)
		for key, options in find_entry_lists(frappe.parse_json(blocks)).items()
	}


def find_entry_lists(blocks: list[dict]) -> dict[str, dict]:
	"""Each list's key and the options the plugin keeps beside it, from anywhere in the block tree."""
	lists = {}
	for block in blocks or []:
		data_key = block.get("dataKey") or {}
		if found := LIST_KEY.fullmatch(data_key.get("key") or ""):
			lists[found.group(1)] = data_key.get("builder_cms") or {}
		lists.update(find_entry_lists(block.get("children")))
	return lists


def get_list_entries(options: dict, include_drafts: bool) -> list[dict]:
	"""A list's entries, newest first, each with the `url` of its page."""
	doctype = get_collection_doctype(options.get("collection"))
	if not doctype:
		return []
	collection = frappe.get_cached_doc(doctype, options["collection"])
	entries = query_page_entries(
		collection.schema,
		fields=[field["fieldname"] for field in collection.fields],
		filters=[to_filter(*row) for row in options.get("filters") or []],
		page_length=cint(options.get("limit")) or 20,
		include_drafts=include_drafts,
	)
	for entry in entries:
		entry["url"] = f"{collection.url}/{entry.slug}"
	return entries


def to_filter(fieldname: str, operator: str, value: str) -> list:
	"""A "like" value typed without a wildcard matches anywhere, as in the dashboard's filters."""
	if "like" in operator and "%" not in value:
		value = f"%{value}%"
	return [fieldname, operator, value]


def is_editor_request() -> bool:
	"""Builder sets `for_preview` for the Preview and thumbnails. The canvas asks through `get_page_data`.

	Both paths check read permission on the Builder Page, so drafts stay with editors.
	"""
	request = getattr(frappe.local, "request", None)
	return bool(getattr(request, "for_preview", False)) or frappe.form_dict.get("method") == "get_page_data"
