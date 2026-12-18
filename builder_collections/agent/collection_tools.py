"""Bob's tools for collections. Most run at once. What deletes data, a collection or a field and
its values, is proposed, and runs only when the user approves it."""

import frappe
from builder.ai.agent import pending
from builder.ai.agent.pending import PendingAction

from builder_collections import api
from builder_collections.agent import as_json
from builder_collections.collections import access, registry
from builder_collections.collections.registry import COLLECTION_DOCTYPE, MAPPED_COLLECTION_DOCTYPE
from builder_collections.collections.schema import FIELD_TYPES

# where a collection's entries live, in Bob's words
SOURCES = {COLLECTION_DOCTYPE: "owned", MAPPED_COLLECTION_DOCTYPE: "mapped"}


def list_collections(ctx, args: dict) -> str:
	return as_json([{**row, "source": SOURCES[row["doctype"]]} for row in registry.get_collections()])


def get_collection(ctx, args: dict) -> str:
	collection = registry.get_collection(args.get("collection"))
	keys = ("name", "label", "url", "template_page")
	described = {key: collection.get(key) for key in keys}
	return as_json(
		{
			**described,
			"dashboard_url": collection.dashboard_url,
			"source": SOURCES[collection.doctype],
			"fields": collection.fields,
		}
	)


def check_fields(fields: list[dict]) -> str | None:
	"""Why a proposed field list cannot work, or None."""
	for field in fields:
		if not (field.get("label") or "").strip():
			return "DECLINED: every field needs a label."
		if field.get("fieldtype") not in FIELD_TYPES:
			return f"DECLINED: {field.get('fieldtype')} is not a field type. Use one of {', '.join(sorted(FIELD_TYPES))}."
	return None


def field_list(fields: list[dict]) -> str:
	return ", ".join(f"{field['label']} ({field['fieldtype']})" for field in fields)


def create_collection(ctx, args: dict) -> str:
	label = (args.get("label") or "").strip()
	fields = args.get("fields") or []
	if not label:
		return "DECLINED: a collection needs a label."
	if not access.CollectionsAccess().can_create:
		return pending.not_permitted("create collections")
	if reason := check_fields(fields):
		return reason
	collection = api.create_collection(label, fields, args.get("url"))
	return (
		f"Created the collection {collection['label']}. Its entries get pages at {collection['url']}/<slug>."
	)


def request_change_fields(ctx, args: dict) -> str | PendingAction | None:
	collection = registry.get_collection(args.get("collection"))
	if collection.is_mapped:
		return "DECLINED: a mapped collection's fields come from its DocType, and change in Desk."
	if not collection.has_permission("write"):
		return pending.not_permitted(f"change the fields of {collection.label}")
	add, change, remove = (args.get(key) or [] for key in ("add", "change", "remove"))
	if reason := check_fields(add):
		return reason
	parts = [f"add {field_list(add)}" if add else "", f"change {len(change)} field(s)" if change else ""]
	if remove:
		parts.append(f"remove {', '.join(remove)}, and their values in every entry")
	summary = f"In '{collection.label}': " + "; ".join(part for part in parts if part) + "?"
	if not remove:
		# adding or changing loses nothing, so it runs at once
		return None
	return PendingAction(
		summary,
		{"collection": collection.name, "add": add, "change": change, "remove": remove},
		confirm="Update fields",
	)


def request_delete_collection(ctx, args: dict) -> str | PendingAction:
	collection = registry.get_collection(args.get("collection"))
	if not collection.has_permission("delete"):
		return pending.not_permitted(f"delete {collection.label}")
	if collection.is_mapped:
		summary = f"Remove the collection '{collection.label}'? Its records stay in Desk."
	else:
		count = collection.schema.count_entries()
		summary = f"Delete the collection '{collection.label}', its {count} entries and its template page?"
	confirm = "Remove" if collection.is_mapped else "Delete"
	return PendingAction(summary, {"collection": collection.name}, confirm=confirm)


def map_doctype(ctx, args: dict) -> str:
	doctype = (args.get("doctype") or "").strip()
	if not access.is_mapping_enabled():
		return "DECLINED: mapping a DocType is turned off on this site."
	if not access.CollectionsAccess().is_manager:
		return pending.not_permitted("map a DocType")
	if not frappe.db.exists("DocType", doctype):
		return f"DECLINED: there is no DocType '{doctype}'."
	if not args.get("fields") or not args.get("slug_field"):
		return "DECLINED: a mapping needs the fields pages show and a slug field (name, or a unique field)."
	keys = ("fields", "slug_field", "published_field", "label", "url")
	collection = api.map_doctype(doctype, *(args.get(key) for key in keys))
	return f"Mapped {doctype} as the collection {collection['label']}, at {collection['url']}/<slug>."
