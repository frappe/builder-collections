"""What the CMS tells Bob, through Builder's builder_agent_context hook."""

import frappe

from builder_cms.collections.registry import get_collection_for_page

DASHBOARD = (
	"Builder CMS is installed. For collections and entries use the cms_ tools, not create_doctype, "
	"seed_sample_data or run_python: a collection is more than a DocType, as it owns a template page "
	"and its fields. Start with cms_list_collections. Everything runs at once, "
	"except what deletes data: deleting a collection or entries, and removing fields, ask the user first. Each "
	"collection's template_page, from cms_list_collections, is the page that shows one entry. Its "
	"blocks read the entry through keys like builder_cms.entry.<fieldname>. Change it with read_page "
	"and edit_page, as any other page."
)


def get_agent_context(page_id: str | None) -> str | None:
	"""For a dashboard chat, how to work with the CMS. For a template page, the entry it shows."""
	if not page_id:
		return DASHBOARD
	# the lookup reads only the page's name
	collection = get_collection_for_page(frappe._dict(name=page_id))
	if not collection:
		return None
	fields = ", ".join(f"{field['fieldname']} ({field['fieldtype']})" for field in collection.fields)
	return (
		f"This page is the template page of the CMS collection '{collection.label}': it shows one entry, "
		f"at {collection.url}/<slug>. A block shows a field of that entry through the key "
		f"builder_cms.entry.<fieldname>. The fields are {fields}. Pages get entries this way, so write "
		"no page data script for them."
	)
