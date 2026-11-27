"""Bob's tools for entries, with the user's own permissions, as the dashboard has them.
Reads and saves run at once. Deleting entries is proposed, and runs only when the user approves."""

import frappe
from builder.ai.agent import pending

from builder_collections.agent import as_json
from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	get_entry_doc,
	new_entry,
)
from builder_collections.collections import registry
from builder_collections.collections.query import to_frappe_query
from builder_collections.collections.references import get_multi_references
from builder_collections.collections.schema import slugify


def list_entries(ctx, args: dict) -> str:
	"""Newest first, in collection words: name, title, slug, published and modified, plus any fields asked for."""
	collection = registry.get_collection(args.get("collection"))
	query = to_frappe_query(
		collection.schema,
		fields=args.get("fields") or [],
		filters=args.get("filters"),
		order_by=args.get("order_by") or "modified desc",
		page_length=min(int(args.get("limit") or 20), 100),
		published_only=False,
	)
	return as_json(collection.schema.get_entries(query, ignore_permissions=False))


def get_entry(ctx, args: dict) -> str:
	collection = registry.get_collection(args.get("collection"))
	if not collection.is_mapped:
		entry = get_entry_doc(collection, args.get("entry")).as_entry()
		return as_json({key: entry.get(key) for key in ("name", *collection.fieldnames)})
	doc = frappe.get_doc(collection.name, args.get("entry"))
	doc.check_permission("read")
	values = doc.as_dict()
	entry = {"name": doc.name, **{fieldname: values.get(fieldname) for fieldname in collection.fieldnames}}
	# a multi-reference is a list of entry names
	for fieldname, reference in get_multi_references(collection.schema).items():
		entry[fieldname] = reference.to_names(values.get(fieldname))
	return as_json(entry)


def assert_known_fields(collection, values: dict) -> None:
	known = set(collection.fieldnames)
	if unknown := set(values) - known:
		frappe.throw(
			f"{collection.label} has no fields {', '.join(sorted(unknown))}. It has {', '.join(sorted(known))}."
		)


def save_entry(ctx, args: dict) -> str:
	"""Creates an entry, or with `entry`, changes one. A new entry's slug follows its title."""
	collection = registry.get_collection(args.get("collection"))
	if collection.is_mapped:
		return f"DECLINED: {collection.label} is mapped, so its records are edited in Desk."
	values = dict(args.get("values") or {})
	assert_known_fields(collection, values)
	if args.get("entry"):
		doc = get_entry_doc(collection, args["entry"], "write")
		doc.set_values(values)
		doc.save()
	else:
		values.setdefault("slug", slugify(values.get("title") or ""))
		doc = new_entry(collection, values)
	return as_json(
		{
			"name": doc.name,
			"title": doc.title,
			"slug": doc.slug,
			"published": doc.published,
			"url": f"{collection.url}/{doc.slug}",
		}
	)


def delete_entries(ctx, args: dict) -> str:
	collection = registry.get_collection(args.get("collection"))
	doctype = collection.entry_doctype
	# an owned collection's entries share one table, so a name must also be of this collection
	filters = {} if collection.is_mapped else {"collection": collection.name}
	names = args.get("entries") or []
	entries = [name for name in names if frappe.db.exists(doctype, {"name": name, **filters})]
	if not entries:
		return "DECLINED: none of those entries exist."
	if not frappe.has_permission(doctype, "delete"):
		return pending.not_permitted(f"delete {collection.label} entries")
	summary = f"Delete {len(entries)} {collection.label} {'entry' if len(entries) == 1 else 'entries'}?"
	ctx.confirm(summary, args={"collection": collection.name, "entries": entries})
	for entry in entries:
		frappe.delete_doc(doctype, entry)
	return f"Deleted {len(entries)} entries."
