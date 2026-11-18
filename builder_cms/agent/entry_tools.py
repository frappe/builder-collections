"""Bob's tools for entries, with the user's own permissions, as the dashboard has them.
Reads and saves run at once. Deleting entries is proposed, and runs only when the user approves."""

import json

import frappe
from builder.ai.agent import pending

from builder_cms.collections import registry
from builder_cms.collections.query import to_frappe_query
from builder_cms.collections.references import get_multi_references
from builder_cms.collections.registry import MAPPED_COLLECTION_DOCTYPE
from builder_cms.collections.schema import slugify


def as_json(value) -> str:
	return json.dumps(value, default=str)


def list_entries(ctx, args: dict) -> str:
	"""Newest first, in CMS words: name, title, slug, published and modified, plus any fields asked for."""
	collection = registry.get_collection(args.get("collection"))
	query = to_frappe_query(
		collection.schema,
		fields=args.get("fields") or [],
		filters=args.get("filters"),
		order_by=args.get("order_by") or "modified desc",
		page_length=min(int(args.get("limit") or 20), 100),
		published_only=False,
	)
	return as_json(frappe.get_list(collection.name, **query))


def get_entry(ctx, args: dict) -> str:
	collection = registry.get_collection(args.get("collection"))
	doc = frappe.get_doc(collection.name, args.get("entry"))
	doc.check_permission("read")
	values = doc.as_dict()
	entry = {
		"name": doc.name,
		**{field["fieldname"]: values.get(field["fieldname"]) for field in collection.fields},
	}
	# a multi-reference is a list of entry names
	for fieldname, reference in get_multi_references(collection.schema).items():
		entry[fieldname] = reference.to_names(values.get(fieldname))
	return as_json(entry)


def to_doc_values(collection, values: dict) -> dict:
	"""The entry's values as the DocType stores them. A multi-reference takes entry names."""
	known = {field["fieldname"] for field in collection.fields}
	if unknown := set(values) - known:
		frappe.throw(
			f"{collection.label} has no fields {', '.join(sorted(unknown))}. It has {', '.join(sorted(known))}."
		)
	stored = dict(values)
	for fieldname, reference in get_multi_references(collection.schema).items():
		if fieldname in stored:
			stored[fieldname] = [{reference.link_field.fieldname: name} for name in stored[fieldname] or []]
	return stored


def save_entry(ctx, args: dict) -> str:
	"""Creates an entry, or with `entry`, changes one. A new entry's slug follows its title."""
	collection = registry.get_collection(args.get("collection"))
	if collection.doctype == MAPPED_COLLECTION_DOCTYPE:
		return f"DECLINED: {collection.label} is mapped, so its records are edited in Desk."
	values = to_doc_values(collection, args.get("values") or {})
	if args.get("entry"):
		doc = frappe.get_doc(collection.name, args["entry"])
		doc.update(values)
		doc.save()
	else:
		values.setdefault("slug", slugify(values.get("title") or ""))
		doc = frappe.get_doc({"doctype": collection.name, **values}).insert()
	return as_json(
		{
			"name": doc.name,
			"title": doc.title,
			"slug": doc.slug,
			"published": doc.published,
			"url": f"{collection.url}/{doc.slug}",
		}
	)


def request_delete_entries(ctx, args: dict) -> str | None:
	collection = registry.get_collection(args.get("collection"))
	entries = [name for name in args.get("entries") or [] if frappe.db.exists(collection.name, name)]
	if not entries:
		return "DECLINED: none of those entries exist."
	if not frappe.has_permission(collection.name, "delete"):
		return pending.not_permitted(f"delete {collection.label} entries")
	summary = f"Delete {len(entries)} {collection.label} {'entry' if len(entries) == 1 else 'entries'}?"
	pending.request_confirmation(
		ctx, "cms_delete_entries", summary, {"collection": collection.name, "entries": entries}
	)
	return None
