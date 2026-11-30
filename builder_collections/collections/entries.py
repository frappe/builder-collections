"""The rows of `Builder Collection Entry`, which hold the entries of every owned collection.

An entry keeps its name, title, slug and published flag as columns, and the collection's own fields
as keys of `data`. Callers name both kinds the same way, as fields of the collection. A filter or a
sort on a key of `data` reads it with the database's JSON functions, so it cannot use an index.
"""

import frappe
from frappe import _
from frappe.query_builder import Order
from frappe.query_builder.functions import Coalesce, Count, JSONContains, JSONExtract, JSONValue, Lower
from frappe.utils import cint, get_timespan_date_range
from frappe.utils.caching import request_cache
from pypika import CustomFunction
from pypika.enums import JSONOperators
from pypika.functions import Cast
from pypika.terms import BasicCriterion, Criterion, ValueWrapper

from builder_collections.collections.registry import (
	COLLECTION_DOCTYPE,
	ENTRY_DOCTYPE,
	FIELD_DOCTYPE,
	get_collection_doctype,
)

ENTRY_COLUMNS = frozenset(
	{"name", "title", "slug", "published", "modified", "creation", "owner", "modified_by"}
)
REFERENCE_TYPES = ("Link", "Table MultiSelect")
# a reference holds an entry's name, a hash, so a filter on it matches the entries it names
REFERENCE_OPERATORS = {
	"=": "in",
	"!=": "not in",
	"in": "in",
	"not in": "not in",
	"like": "in",
	"not like": "not in",
}
CHECKED = frozenset({1, "1", "true", "Yes"})
JSONRemove = CustomFunction("JSON_REMOVE", ["json", "path"])
JSONExtractPath = CustomFunction("jsonb_extract_path", ["json", "key"])

CONDITIONS = {
	"=": lambda term, value: term == value,
	"!=": lambda term, value: (term != value) | term.isnull(),
	">": lambda term, value: term > value,
	"<": lambda term, value: term < value,
	">=": lambda term, value: term >= value,
	"<=": lambda term, value: term <= value,
	"like": lambda term, value: Lower(term).like(value.lower()),
	"not like": lambda term, value: Lower(term).not_like(value.lower()) | term.isnull(),
	"in": lambda term, value: term.isin(value),
	"not in": lambda term, value: term.notin(value) | term.isnull(),
	"is": lambda term, value: term.notnull() if value == "set" else term.isnull(),
	"between": lambda term, value: term.between(*value),
	"timespan": lambda term, value: term.between(*get_timespan_date_range(value)),
}


def select_entries(
	schema,
	fields=(),
	filters=None,
	order_by: str | None = "modified desc",
	start: int = 0,
	page_length: int = 20,
	ignore_permissions: bool = True,
) -> list[dict]:
	"""Rows with the asked fields, in collection words. A key of `data` an entry does not have is None."""
	keys = [field for field in fields if field not in ENTRY_COLUMNS]
	columns = [field for field in fields if field in ENTRY_COLUMNS]
	query = get_entry_query(schema, [*columns, "data"], filters, ignore_permissions)
	query = add_sort(query, schema, order_by or "modified desc").limit(page_length).offset(start)
	return [to_entry(row, keys) for row in query.run(as_dict=True)]


def count_entries(schema, filters=None, ignore_permissions: bool = True) -> int:
	return get_entry_query(schema, Count("*"), filters, ignore_permissions).run()[0][0]


def get_entry_query(schema, fields, filters, ignore_permissions: bool):
	"""Column filters go through Frappe, as in a list view. Each filter on a key of `data` is added here."""
	conditions = list(normalize_filters(filters))
	query = frappe.qb.get_query(
		ENTRY_DOCTYPE,
		fields=fields,
		filters=[
			["collection", "=", schema.name],
			*[row for row in conditions if row[0] in ENTRY_COLUMNS],
		],
		ignore_permissions=ignore_permissions,
		db_query_compat=True,
	)
	for fieldname, operator, value in conditions:
		if fieldname not in ENTRY_COLUMNS:
			query = query.where(get_condition(schema, fieldname, operator, value))
	return query


def normalize_filters(filters):
	"""Each filter as (fieldname, operator, value), from a dict or a list of 2, 3 or 4 items, as Frappe takes them."""
	if isinstance(filters, dict):
		filters = [
			[key, *value] if isinstance(value, list | tuple) else [key, value]
			for key, value in filters.items()
		]
	for row in filters or ():
		row = list(row)
		if len(row) == 4:
			row = row[1:]
		if len(row) == 2:
			row = [row[0], "=", row[1]]
		if len(row) != 3:
			frappe.throw(_("A filter is [field, operator, value]."))
		yield row[0], str(row[1]).lower(), row[2]


def get_condition(schema, fieldname: str, operator: str, value):
	field = get_field(schema, fieldname)
	if field.fieldtype == "Table MultiSelect":
		frappe.throw(_("{0} holds several entries. It cannot be a filter.").format(fieldname))
	if operator not in CONDITIONS:
		frappe.throw(_("Filters cannot use {0}.").format(operator))
	term = get_data_term(fieldname, field.fieldtype)
	if field.fieldtype == "Link" and operator in REFERENCE_OPERATORS and is_owned(field.options):
		names = get_entry_names(field.options, value, operator.endswith("like"))
		return CONDITIONS[REFERENCE_OPERATORS[operator]](term, names or [""])
	return CONDITIONS[operator](term, to_query_value(field.fieldtype, value))


def is_owned(collection: str | None) -> bool:
	return bool(collection) and get_collection_doctype(collection) == COLLECTION_DOCTYPE


def get_entry_names(collection: str, value, is_like: bool = False) -> list[str]:
	"""The entries of `collection` that a filter names, by title as the list's picker shows them, or by name."""
	values = value if isinstance(value, list | tuple) else [value]
	entry = frappe.qb.DocType(ENTRY_DOCTYPE)
	if is_like:
		match = Criterion.any(Lower(entry.title).like(str(item).lower()) for item in values)
	else:
		match = entry.title.isin(values) | entry.name.isin(values)
	query = frappe.qb.from_(entry).select(entry.name).where((entry.collection == collection) & match)
	return [row[0] for row in query.run()]


def to_query_value(fieldtype: str, value):
	"""A number field compares numbers, and a Check takes Yes and No as Desk's filters give them."""
	if fieldtype not in ("Int", "Check") or value in ("set", "not set"):
		return value
	if fieldtype == "Check":
		return [int(item in CHECKED) for item in value] if isinstance(value, list) else int(value in CHECKED)
	return [cint(item) for item in value] if isinstance(value, list) else cint(value)


def get_fieldtype(schema, fieldname: str) -> str:
	return get_field(schema, fieldname).fieldtype


def get_field(schema, fieldname: str):
	field = next((field for field in schema.fields if field.fieldname == fieldname), None)
	if not field:
		frappe.throw(_("This collection has no field {0}.").format(fieldname))
	return field


def get_data_term(fieldname: str, fieldtype: str):
	"""The value of a key of `data` as text, or as a number for a number field. A missing Check is 0."""
	data = frappe.qb.DocType(ENTRY_DOCTYPE).data
	is_postgres = frappe.db.db_type == "postgres"
	text = data.get_text_value(fieldname) if is_postgres else JSONValue(data, f"$.{fieldname}")
	if fieldtype not in ("Int", "Check"):
		return text
	number = Cast(text, "BIGINT" if is_postgres else "SIGNED")
	return Coalesce(number, 0) if fieldtype == "Check" else number


def add_sort(query, schema, order_by: str):
	"""`order_by` is one or more `field direction`, separated by commas."""
	entry = frappe.qb.DocType(ENTRY_DOCTYPE)
	for part in order_by.split(","):
		fieldname, _space, direction = part.strip().partition(" ")
		fieldname = fieldname.strip('`"').rpartition(".")[2].strip('`"')
		order = Order.desc if direction.strip().lower() == "desc" else Order.asc
		if fieldname in ENTRY_COLUMNS:
			term = entry[fieldname]
		else:
			term = get_data_term(fieldname, get_fieldtype(schema, fieldname))
		query = query.orderby(term, order=order)
	return query


def to_entry(row: dict, keys: list[str]) -> dict:
	data = frappe.parse_json(row.pop("data", None)) or {}
	row.update({key: data.get(key) for key in keys})
	return row


def get_titles(collection: str, names: set[str], published_only: bool) -> dict[str, str]:
	filters = {"collection": collection, "name": ["in", list(names)]}
	if published_only:
		filters["published"] = 1
	return dict(frappe.get_all(ENTRY_DOCTYPE, filters=filters, fields=["name", "title"], as_list=True))


def get_existing_names(collection: str, names: set[str]) -> set[str]:
	filters = {"collection": collection, "name": ["in", list(names)]}
	return set(frappe.get_all(ENTRY_DOCTYPE, filters=filters, pluck="name"))


def remove_data_key(collection: str, fieldname: str) -> None:
	"""One statement for all entries of the collection."""
	entry = frappe.qb.DocType(ENTRY_DOCTYPE)
	if frappe.db.db_type == "postgres":
		value = Cast(entry.data, "jsonb") - fieldname
	else:
		value = JSONRemove(entry.data, f"$.{fieldname}")
	frappe.qb.update(entry).set(entry.data, value).where(entry.collection == collection).run()


def delete_collection_entries(collection: str) -> None:
	frappe.db.delete(ENTRY_DOCTYPE, {"collection": collection})


@request_cache
def get_referencing_fields(collection: str) -> list[dict]:
	"""The reference fields that link to `collection`. A bulk delete asks once, as Frappe's `get_link_fields` does."""
	return frappe.get_all(
		FIELD_DOCTYPE,
		filters={
			"options": collection,
			"fieldtype": ["in", REFERENCE_TYPES],
			"parenttype": "Builder Collection",
		},
		fields=["parent", "fieldname", "fieldtype"],
	)


def clear_referencing_fields() -> None:
	"""A field added later in the same request must still block a delete."""
	if (cache := getattr(frappe.local, "request_cache", None)) is not None:
		cache.pop(get_referencing_fields.__wrapped__, None)


def find_referencing_entry(collection: str, name: str) -> tuple[str, str] | None:
	"""The first entry, as (collection, name), whose reference or multi-reference holds `name`."""
	entry = frappe.qb.DocType(ENTRY_DOCTYPE)
	for field in get_referencing_fields(collection):
		if field.fieldtype == "Link":
			holds = get_data_term(field.fieldname, "Link") == name
		else:
			holds = get_list_contains(field.fieldname, name)
		found = (
			frappe.qb.from_(entry)
			.select(entry.name)
			.where((entry.collection == field.parent) & holds)
			.limit(1)
			.run()
		)
		if found:
			return field.parent, found[0][0]
	return None


def get_list_contains(fieldname: str, name: str):
	data = frappe.qb.DocType(ENTRY_DOCTYPE).data
	if frappe.db.db_type == "postgres":
		names = ValueWrapper(frappe.as_json([name], indent=None))
		return BasicCriterion(JSONOperators.CONTAINS, JSONExtractPath(Cast(data, "jsonb"), fieldname), names)
	return JSONContains(JSONExtract(data, f"$.{fieldname}"), name)
