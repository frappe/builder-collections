"""What the app tells Bob, through its workspace (CollectionsWorkspace): its guide, in every turn, and
what a template page shows, on that page."""

import frappe

from builder_collections.collections.registry import get_collection_for_page

GUIDE = (
	"Builder Collections is installed. For collections and entries use the collections_ tools, not create_doctype, "
	"seed_sample_data or run_python: a collection is more than a DocType, as it owns a template page "
	"and its fields. Start with collections_list. Everything runs at once, "
	"except what deletes data: deleting a collection or entries, and removing fields, ask the user first. Each "
	"collection's template_page, from collections_list, is the page that shows one entry. Its "
	"blocks read the entry through keys like builder_collections.entry.<fieldname>. To change it, or build "
	"it while it is empty, open it as any other page, with open_workspace('builder/page', <page>), then use the page tools. "
	"When the user asks to open a collection or an entry, call show_screen with its dashboard_url (collections_get) "
	"or edit_url (the entry tools) as `path`, and for its template page, the page id as `page`. To show an entry "
	"on its template page, such as the entry the user is on, pass that entry's template_page_url as `path`. Link only these "
	"URLs in replies, and never build one yourself. "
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


def get_page_context(page_id: str) -> str | None:
	"""For a collection's template page, the entry it shows."""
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
