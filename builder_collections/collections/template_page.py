"""The Builder Page that shows one entry of a collection. The collection makes it and is the only writer of its route."""

import frappe
from frappe import _

from builder_collections.collections.registry import find_collection

PAGE_DOCTYPE = "Builder Page"

# the same blocks as the plugin's editor/entryBlocks.ts, which the add panel's Entry Details uses
SHOWN_FIELDTYPES = ("Attach Image", "Text Editor", "Data", "Small Text", "Date", "Int")
TEXT_STYLES = {
	"h1": {"fontSize": "40px", "fontWeight": "600", "lineHeight": "1.2"},
	"p": {"fontSize": "16px", "lineHeight": "1.6"},
	"div": {"fontSize": "16px", "lineHeight": "1.6"},
}
IMAGE_STYLES = {"width": "100%", "height": "auto", "objectFit": "cover", "borderRadius": "8px"}
ENTRY_DETAILS_STYLES = {
	"display": "flex",
	"flexDirection": "column",
	"gap": "24px",
	"width": "100%",
	"maxWidth": "768px",
	"padding": "64px 24px",
}
ROOT_STYLES = {"display": "flex", "flexWrap": "wrap", "flexShrink": 0, "flexDirection": "column", "alignItems": "center"}


def get_route(url: str) -> str:
	return f"{url.strip('/')}/:slug"


def make_template_page(label: str, url: str, fields: list[dict]) -> str:
	"""Starts unpublished, so entries get live addresses only after someone publishes it. Its draft shows
	the entry's fields."""
	page = frappe.new_doc(PAGE_DOCTYPE, page_title=label, route=get_route(url), published=0)
	if shown := [field for field in fields if is_shown(field)]:
		page.draft_blocks = [get_root_block(shown)]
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


def is_shown(field: dict) -> bool:
	"""References and flags get no block. A page can still bind a reference, which gives its title."""
	return field["fieldtype"] in SHOWN_FIELDTYPES and field["fieldname"] != "slug"


def get_root_block(fields: list[dict]) -> dict:
	entry_details = {
		"blockId": frappe.generate_hash(length=9),
		"element": "div",
		"blockName": "Entry Details",
		"baseStyles": ENTRY_DETAILS_STYLES,
		"children": [get_entry_field_block(field) for field in fields],
	}
	root = {"blockId": "root", "element": "div", "originalElement": "body", "draggable": False}
	return {**root, "baseStyles": ROOT_STYLES, "children": [entry_details]}


def get_entry_field_block(field: dict) -> dict:
	"""Builder shows a block's own text, the label, when its field is empty, so the block shows only when
	the field is set. A number of 0 would hide, so numbers always show."""
	key = f"builder_collections.entry.{field['fieldname']}"
	block = {"blockId": frappe.generate_hash(length=9), "blockName": field["label"], **get_field_block(field, key)}
	if field["fieldtype"] != "Int":
		block["visibilityCondition"] = {"key": key, "comesFrom": "dataScript"}
	return block


def get_field_block(field: dict, key: str) -> dict:
	if field["fieldname"] == "title":
		return get_text_block(field, "h1", key)
	if field["fieldtype"] == "Attach Image":
		return {
			"element": "img",
			"attributes": {"alt": ""},
			"baseStyles": IMAGE_STYLES,
			"dynamicValues": [bind(key, "attribute", "src")],
		}
	if field["fieldtype"] == "Text Editor":
		# rich text is HTML, which the editor draws only in Builder's HTML block
		return {**get_text_block(field, "div", key), "originalElement": "__raw_html__"}
	return get_text_block(field, "p", key)


def get_text_block(field: dict, element: str, key: str) -> dict:
	return {
		"element": element,
		"innerHTML": field["label"],
		"baseStyles": TEXT_STYLES[element],
		"dynamicValues": [bind(key, "key", "innerHTML")],
	}


def bind(key: str, type: str, property: str) -> dict:
	return {"key": key, "comesFrom": "dataScript", "type": type, "property": property}
