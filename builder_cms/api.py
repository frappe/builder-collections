"""Whitelisted methods. A collection is named by its DocType, such as `CMS Blog Post`."""

import frappe

from builder_cms.builder_cms.doctype.cms_collection.cms_collection import CMSCollection
from builder_cms.builder_cms.doctype.cms_mapped_collection.cms_mapped_collection import CMSMappedCollection
from builder_cms.collections import access, registry
from builder_cms.collections.schema import has_value


@frappe.whitelist()
def get_collections() -> list[dict]:
	return [collection.describe() for collection in registry.get_collections()]


@frappe.whitelist()
def get_collection(collection: str) -> dict:
	return registry.get_collection(collection).describe()


@frappe.whitelist()
def get_fields(collection: str) -> list[dict]:
	"""The fields pages may show. A reference also gives the collection it links to, as `links_to`."""
	return registry.get_collection(collection).fields


@frappe.whitelist(methods=["POST"])
def create_collection(label: str, fields: list[dict] | None = None, url: str | None = None) -> dict:
	return CMSCollection.create(label, fields, url).describe()


@frappe.whitelist(methods=["POST"])
def map_doctype(
	doctype: str,
	fields: list[str],
	slug_field: str,
	published_field: str | None = None,
	label: str | None = None,
	url: str | None = None,
) -> dict:
	return CMSMappedCollection.map(doctype, fields, slug_field, published_field, label, url).describe()


@frappe.whitelist(methods=["POST"])
def update_collection(collection: str, label: str | None = None, url: str | None = None) -> dict:
	document = registry.get_collection(collection)
	document.update({key: value for key, value in {"label": label, "url": url}.items() if value})
	document.save()
	return document.describe()


@frappe.whitelist(methods=["POST"])
def update_fields(
	collection: str,
	add: list[dict] | None = None,
	change: list[dict] | None = None,
	remove: list[str] | None = None,
) -> list[dict]:
	document = registry.get_collection(collection)
	document.update_fields(add or (), change or (), remove or ())
	return document.fields


@frappe.whitelist(methods=["POST"])
def delete_collection(collection: str) -> None:
	registry.get_collection(collection).delete()


@frappe.whitelist()
def get_mappable_doctypes() -> list[str]:
	access.CMSAccess().assert_manager()
	return frappe.get_all("DocType", filters={"istable": 0, "issingle": 0}, pluck="name", order_by="name asc")


@frappe.whitelist()
def get_doctype_fields(doctype: str) -> list[dict]:
	"""The fields a manager can make public, or pick as the slug or the published flag."""
	access.CMSAccess().assert_manager()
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
def query_entries(
	collection: str,
	fields: list[str] | None = None,
	filters: dict | list | None = None,
	order_by: str = "modified desc",
	start: int = 0,
	page_length: int = 20,
) -> list[dict]:
	return registry.get_collection(collection).entries().query(fields, filters, order_by, start, page_length)


@frappe.whitelist()
def get_entry(collection: str, name: str) -> dict:
	return registry.get_collection(collection).entries().get(name)


@frappe.whitelist(methods=["POST"])
def save_entry(collection: str, entry: dict) -> dict:
	return registry.get_collection(collection).entries().save(entry)


@frappe.whitelist(methods=["POST"])
def delete_entry(collection: str, name: str) -> None:
	registry.get_collection(collection).entries().delete(name)


@frappe.whitelist()
def get_access() -> dict:
	return access.CMSAccess().as_dict()


@frappe.whitelist(methods=["POST"])
def set_cms_roles(roles: list[str]) -> list[str]:
	return access.set_cms_roles(roles)
