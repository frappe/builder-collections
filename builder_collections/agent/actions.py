"""The handlers of the tools that need approval: each runs once the user approves the card, with the
args the card saved. Each runs as that user, through the app's own API, which checks their
permissions. Each returns what happened, for the chat."""

import frappe

from builder_collections import api
from builder_collections.builder_collections.doctype.builder_collection_import.builder_collection_import import (
	new_import,
)
from builder_collections.collections import registry
from builder_collections.collections.registry import IMPORT_DOCTYPE


def apply_change_fields(ctx, payload: dict) -> str:
	api.update_fields(payload["collection"], payload.get("add"), payload.get("change"), payload.get("remove"))
	return f"Changed the fields of {registry.get_collection(payload['collection']).label}."


def apply_delete_collection(ctx, payload: dict) -> str:
	label = registry.get_collection(payload["collection"]).label
	api.delete_collection(payload["collection"])
	return f"Removed the collection {label}."


def apply_delete_entries(ctx, payload: dict) -> str:
	doctype = registry.get_collection(payload["collection"]).entry_doctype
	for entry in payload["entries"]:
		frappe.delete_doc(doctype, entry)
	return f"Deleted {len(payload['entries'])} entries."


def apply_start_import(ctx, payload: dict) -> str:
	collection_import = new_import(
		payload["collection"],
		payload["source"],
		payload["field_map"],
		payload.get("defaults"),
		payload.get("create_missing"),
		total=payload.get("total"),
	)
	label = registry.get_collection(payload["collection"]).label
	return (
		f"Started the import into {label}. It runs in the background, and the posts arrive as drafts. "
		f"Progress shows in {IMPORT_DOCTYPE} {collection_import.name}."
	)
