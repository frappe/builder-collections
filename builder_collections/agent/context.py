"""What the app tells Bob in every turn, through its workspace (CollectionsWorkspace)."""

import frappe

from builder_collections.collections.registry import get_collection_for_page

DASHBOARD = (
	"Builder Collections is installed. For collections and entries use the collections_ tools, not create_doctype, "
	"seed_sample_data or run_python: a collection is more than a DocType, as it owns a template page "
	"and its fields. Start with collections_list. Everything runs at once, "
	"except what deletes data: deleting a collection or entries, and removing fields, ask the user first. Each "
	"collection's template_page, from collections_list, is the page that shows one entry. Its "
	"blocks read the entry through keys like builder_collections.entry.<fieldname>. To change it, or build "
	"it while it is empty, call work_on_page with it, as with any other page. "
	"To import a user's blog posts into a collection, use the blog_import_ "
	"tools, not read_url or collections_save_entry: they copy each post's HTML and images exactly, and you "
	"never retype a post. 1. Call blog_import_inspect_page on the blog's index page. If it lists a feed, try "
	"that first, as a feed source. 2. Otherwise inspect one post page too, and write a scrape recipe from "
	"the selectors you got. 3. Call blog_import_try_source and fix the selectors until title, body and date "
	"are right in every sample. 4. Pick or create an owned collection with a Text Editor field for the body "
	"(and Attach Image and Date fields if the posts have them). 5. Call blog_import_start. The user approves "
	"it, and the import runs in the background. If blog_import_start declines because a required field has no "
	"value, such as an author that is not in the Authors collection, ask the user: create the missing entries, "
	"or use one entry for every post. A site that builds its pages with JavaScript has no posts in "
	"its HTML: then ask the user for the blog's feed URL. Import only blogs the user owns or may copy."
)


def get_guide(page_id: str | None) -> str | None:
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
