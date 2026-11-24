"""What the app tells Bob, through Builder's builder_agent_context hook."""

import frappe

from builder_collections.collections.registry import get_collection_for_page

DASHBOARD = (
	"Builder Collections is installed. For collections and entries use the collections_ tools, not create_doctype, "
	"seed_sample_data or run_python: a collection is more than a DocType, as it owns a template page "
	"and its fields. Start with collections_list. Everything runs at once, "
	"except what deletes data: deleting a collection or entries, and removing fields, ask the user first. Each "
	"collection's template_page, from collections_list, is the page that shows one entry. Its "
	"blocks read the entry through keys like builder_collections.entry.<fieldname>. To change it, or build "
	"it while it is empty, call work_on_page with it, as with any other page."
)


def get_agent_context(page_id: str | None) -> str | None:
	"""For a dashboard chat, how to work with collections. For a template page, the entry it shows."""
	if not page_id:
		return DASHBOARD
	# the lookup reads only the page's name
	collection = get_collection_for_page(frappe._dict(name=page_id))
	if not collection:
		return None
	fields = ", ".join(f"{field['fieldname']} ({field['fieldtype']})" for field in collection.fields)
	return (
		f"This page is the template page of the collection '{collection.label}': it shows one entry, "
		f"at {collection.url}/<slug>. A block shows a field of that entry through the key "
		f"builder_collections.entry.<fieldname>. The fields are {fields}. Pages get entries this way, so write "
		"no page data script for them."
	)
