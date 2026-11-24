"""The values of an entry's own fields, as its `data` stores them. Frappe checks a DocType's fields
on save, but not the keys inside a JSON field, so this module does the same checks for them."""

import frappe
from frappe import _
from frappe.utils import cint, getdate
from frappe.utils.html_utils import sanitize_html

from builder_collections.collections.entries import get_existing_names
from builder_collections.collections.registry import COLLECTION_DOCTYPE, get_collection_doctype

DATA_LENGTH = 140
# Frappe cleans the HTML out of these on save. Text Editor also gets its links made clickable
SANITIZED_TYPES = frozenset({"Data", "Small Text", "Text Editor"})


def clean_data(collection, data: dict) -> dict:
	"""Refuses a key the collection has no field for. Keeps each value in its field's type, and leaves out empty ones."""
	fields = {field.fieldname: field for field in collection.entry_fields}
	if unknown := set(data) - set(fields):
		frappe.throw(_("{0} has no fields {1}.").format(collection.label, ", ".join(sorted(unknown))))
	cleaned = {}
	for fieldname, field in fields.items():
		value = to_stored_value(collection, field, data.get(fieldname))
		if value not in (None, "", []):
			cleaned[fieldname] = value
	return cleaned


def to_stored_value(collection, field, value):
	"""A number is stored as 0 when empty, as Frappe stores an Int or a Check column."""
	if field.fieldtype in ("Int", "Check"):
		number = cint(value)
		return int(bool(number)) if field.fieldtype == "Check" else number
	if value in (None, "", []):
		return None
	if field.fieldtype == "Table MultiSelect":
		return to_names(value)
	if field.fieldtype == "Date":
		return getdate(value).isoformat()
	return to_text(collection, field, value)


def to_text(collection, field, value) -> str:
	text = str(value)
	if field.fieldtype == "Data" and len(text) > DATA_LENGTH:
		message = _("{0}: '{1}' ({3}) will get truncated, as max characters allowed is {2}")
		frappe.throw(
			message.format(collection.name, field.label, DATA_LENGTH, len(text)),
			frappe.CharacterLengthExceededError,
		)
	if field.fieldtype in SANITIZED_TYPES and ("<" in text or ">" in text):
		text = sanitize_html(text, linkify=field.fieldtype == "Text Editor")
	return text


def to_names(value) -> list[str]:
	"""A multi-reference as a list of entry names. It takes names, rows such as `{"entry": "a1"}`, or `a1, b2`."""
	if isinstance(value, str):
		value = value.split(",")
	names = [item.get("entry") if isinstance(item, dict) else item for item in value]
	return list(dict.fromkeys(str(name).strip() for name in names if name and str(name).strip()))


def assert_references_exist(collection, data: dict) -> None:
	"""One query for each reference field, as Frappe checks each Link on save."""
	for field in collection.entry_fields:
		value = data.get(field.fieldname)
		if field.fieldtype not in ("Link", "Table MultiSelect") or not value:
			continue
		names = set(value if isinstance(value, list) else [value])
		if missing := names - get_existing_entry_names(field.options, names):
			frappe.throw(
				_("Could not find {0}: {1}").format(field.label, ", ".join(sorted(missing))),
				frappe.LinkValidationError,
			)


def get_existing_entry_names(collection: str, names: set[str]) -> set[str]:
	"""A reference can link to an owned collection's entries or to a mapped collection's records."""
	if get_collection_doctype(collection) == COLLECTION_DOCTYPE:
		return get_existing_names(collection, names)
	return set(frappe.get_all(collection, filters={"name": ["in", list(names)]}, pluck="name"))
