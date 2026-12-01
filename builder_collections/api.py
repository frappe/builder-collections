"""Whitelisted methods. A collection is named by its DocType, such as `Collection Blog Post`."""

import frappe

from builder_collections.builder_collections.doctype.builder_collection.builder_collection import (
	BuilderCollection,
)
from builder_collections.builder_collections.doctype.builder_collection_import import (
	builder_collection_import,
)
from builder_collections.builder_collections.doctype.builder_collection_import.builder_collection_import import (
	new_import,
)
from builder_collections.builder_collections.doctype.builder_mapped_collection.builder_mapped_collection import (
	BuilderMappedCollection,
)
from builder_collections.collections import access, entry_preview, page_data, registry
from builder_collections.collections.schema import has_value
from builder_collections.imports.importer import Importer
from builder_collections.imports.mapping import get_new_fields
from builder_collections.imports.preview import find_feed, preview_source, with_scheme
from builder_collections.imports.records import Column
from builder_collections.imports.sources import get_source
from builder_collections.imports.website import get_feed_source, infer_recipe


@frappe.whitelist()
def get_collections() -> list[dict]:
	return registry.get_collections()


@frappe.whitelist()
def get_collection(collection: str) -> dict:
	return registry.get_collection(collection).as_dict()


@frappe.whitelist()
def get_fields(collection: str) -> list[dict]:
	"""The fields pages may show. A reference also gives the collection it links to, as `links_to`."""
	return registry.get_collection(collection).fields


@frappe.whitelist()
def get_list_entries(collection: str, limit: int = 20, filters: list | None = None) -> list[dict]:
	"""A Collection List's entries for the editor canvas, drafts included."""
	registry.get_collection(collection)
	options = {"collection": collection, "limit": limit, "filters": filters}
	return page_data.get_list_entries(options, include_drafts=True)


@frappe.whitelist(methods=["POST"])
def get_entry_preview_html(collection: str, entry: dict):
	"""The collection's template page with `entry` as the form holds it, so edits show before Save."""
	return entry_preview.get_entry_preview_html(registry.get_collection(collection), entry)


@frappe.whitelist(methods=["POST"])
def create_collection(label: str, fields: list[dict] | None = None, url: str | None = None) -> dict:
	return BuilderCollection.create(label, fields, url).as_dict()


@frappe.whitelist(methods=["POST"])
def map_doctype(
	doctype: str,
	fields: list[str],
	slug_field: str,
	published_field: str | None = None,
	label: str | None = None,
	url: str | None = None,
) -> dict:
	return BuilderMappedCollection.map(doctype, fields, slug_field, published_field, label, url).as_dict()


@frappe.whitelist(methods=["POST"])
def update_collection(collection: str, label: str | None = None, url: str | None = None) -> dict:
	document = registry.get_collection(collection)
	document.update({key: value for key, value in {"label": label, "url": url}.items() if value})
	document.save()
	return document.as_dict()


@frappe.whitelist(methods=["POST"])
def update_fields(
	collection: str,
	add: list[dict] | None = None,
	change: list[dict] | None = None,
	remove: list[str] | None = None,
	order: list[str] | None = None,
) -> list[dict]:
	document = registry.get_collection(collection)
	document.update_fields(add or (), change or (), remove or (), order or ())
	return document.fields


@frappe.whitelist(methods=["POST"])
def delete_collection(collection: str) -> None:
	registry.get_collection(collection).delete()


@frappe.whitelist()
def get_mappable_doctypes() -> list[str]:
	access.CollectionsAccess().assert_can_map()
	return frappe.get_all("DocType", filters={"istable": 0, "issingle": 0}, pluck="name", order_by="name asc")


@frappe.whitelist()
def get_doctype_fields(doctype: str) -> list[dict]:
	"""The fields a manager can make public, or pick as the slug or the published flag."""
	access.CollectionsAccess().assert_can_map()
	fields = [field for field in frappe.get_meta(doctype).fields if field.fieldname and has_value(field)]
	return [
		{
			"fieldname": field.fieldname,
			"label": field.label,
			"fieldtype": field.fieldtype,
			"unique": field.unique,
		}
		for field in fields
	]


@frappe.whitelist()
def get_access() -> dict:
	return access.CollectionsAccess().as_dict()


@frappe.whitelist(methods=["POST"])
def set_access_roles(roles: list[str]) -> list[str]:
	return access.set_access_roles(roles)


@frappe.whitelist(methods=["POST"])
def preview_import(source: dict) -> dict:
	"""The source's columns and first records. A feed may be given by its site's address. A site with no
	feed gives a scrape recipe, worked out from the page that lists its posts."""
	frappe.has_permission(registry.IMPORT_DOCTYPE, "create", throw=True)
	if source.get("type") == "feed":
		url = with_scheme(source.get("url") or "")
		feed = find_feed(url)
		# a site with no feed is read from its pages, with the recipe Bob would write
		source = get_feed_source(feed) if feed else infer_recipe(url)
	return {"source": source, **preview_source(source)}


@frappe.whitelist(methods=["POST"])
def check_import(
	columns: list[dict],
	column_values: dict,
	collection: str | None = None,
	field_map: dict | None = None,
	defaults: dict | None = None,
	create_missing: list[str] | None = None,
	filled: dict | None = None,
	read: int | None = None,
	record_names: list[str] | None = None,
) -> dict:
	"""What an import into `collection` would do, from a preview: its column values, and how many records it
	read and how many have a value in each column. With no collection, the fields a new one would get."""
	frappe.has_permission(registry.IMPORT_DOCTYPE, "create", throw=True)
	columns = [Column(**column) for column in columns]
	if not collection:
		return {"new_fields": get_new_fields(columns)}
	importer = Importer(registry.get_collection(collection), columns, field_map, defaults, create_missing)
	preview = {"column_values": column_values, "filled": filled, "read": read, "record_names": record_names}
	return importer.get_check(preview)


@frappe.whitelist(methods=["POST"])
def start_import(
	source: dict,
	collection: str | None = None,
	label: str | None = None,
	field_map: dict | None = None,
	defaults: dict | None = None,
	create_missing: list[str] | None = None,
	update_existing: bool = False,
	total: int | None = None,
) -> dict:
	"""Into the owned `collection`, or into a new collection named `label` with a field for each column."""
	frappe.has_permission(registry.IMPORT_DOCTYPE, "create", throw=True)
	if not collection:
		collection = BuilderCollection.create(label, get_new_fields(get_source(source).columns)).name
		field_map = None
	started = new_import(collection, source, field_map, defaults, create_missing, update_existing, total)
	return {"name": started.name, "collection": collection}


@frappe.whitelist(methods=["POST"])
def rerun_import(name: str) -> dict:
	"""Runs an import again. What it imported before is skipped, so this retries what failed."""
	frappe.has_permission(registry.IMPORT_DOCTYPE, "create", throw=True)
	started = builder_collection_import.rerun_import(name)
	return {"name": started.name, "collection": started.collection}
