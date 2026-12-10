"""The tools the app gives Bob in every turn, through its workspace (CollectionsWorkspace)."""

from builder.ai.agent.registry import Tool

from builder_collections.agent import actions, collection_tools, entry_tools, import_tools
from builder_collections.collections import access

COLLECTION = {
	"type": "string",
	"description": "The collection's name, such as 'Collection Blog Posts', from collections_list.",
}
FIELDS = {
	"type": "array",
	"description": "Fields to add. fieldtype is one of Data (plain text), Small Text (long text), Text Editor "
	"(rich text, HTML), Attach Image, Date, Int, Check, Link (one entry of another collection) or Table "
	"MultiSelect (several entries). A reference gives that collection's name as options. Title, slug and "
	"published come with every collection.",
	"items": {
		"type": "object",
		"properties": {
			"label": {"type": "string"},
			"fieldtype": {"type": "string"},
			"reqd": {"type": "integer", "description": "1 for a required field."},
			"options": {"type": "string", "description": "For a reference: the collection it points to."},
		},
		"required": ["label", "fieldtype"],
	},
}

SOURCE = {
	"type": "object",
	"description": 'A feed: {"type": "feed", "url": ...}. A scrape recipe: {"type": "scrape", "index_url": the '
	'page that lists posts, "post_links": a CSS selector of the links to posts, "next_page": a CSS selector of '
	'the link to the next index page (optional), "max_pages": up to 50 (default 10), "fields": {"title": ..., '
	'"body": ..., "excerpt": ..., "published_on": ..., "cover_image": ..., "author": ..., "tags": ...}}. Each '
	"field is a CSS selector on a post page. End it with @attribute to read an attribute, such as "
	'"time@datetime" or "meta[property=\'og:image\']@content". title and body are required. body keeps the '
	"element's inner HTML, and tags reads every element the selector finds.",
}
FIELD_MAP = {
	"type": "object",
	"description": "Optional. Column (from blog_import_try_source's columns) to the collection's fieldname. "
	"Left out, each column goes to the field with its name, else to a field of a fitting type.",
}
DEFAULTS = {
	"type": "object",
	"description": "Optional. Fieldname to one value for every post that has none, such as a required field "
	"no column fills. A reference takes an entry's name or title. With the field in create_missing, a new "
	"name becomes one new entry.",
}
CREATE_MISSING = {
	"type": "array",
	"items": {"type": "string"},
	"description": "Optional. Reference fields, such as author, whose names with no entry become new entries.",
}

# each step's line in the chat: (while running, once done)
LABELS = {
	"collections_list": ("Reading the collections", "Read the collections"),
	"collections_get": ("Reading the collection's fields", "Read the collection's fields"),
	"collections_create": ("Creating a collection", "Created a collection"),
	"collections_change_fields": ("Changing the fields", "Changed the fields"),
	"collections_delete": ("Proposing to delete a collection", "Proposed to delete a collection"),
	"collections_map_doctype": ("Mapping a DocType", "Mapped a DocType"),
	"collections_list_entries": ("Reading the entries", "Read the entries"),
	"collections_get_entry": ("Reading an entry", "Read an entry"),
	"collections_save_entry": ("Saving an entry", "Saved an entry"),
	"collections_delete_entries": ("Proposing to delete entries", "Proposed to delete entries"),
	"blog_import_inspect_page": ("Reading the page", "Read the page"),
	"blog_import_try_source": ("Trying the first posts", "Tried the first posts"),
	"blog_import_start": ("Proposing the import", "Proposed the import"),
}


def tool(
	name: str,
	side: str,
	description: str,
	handler,
	properties: dict,
	required: list[str],
	needs_approval=None,
) -> Tool:
	parameters = {"type": "object", "properties": properties, "required": required}
	return Tool(
		name=name,
		side=side,
		description=description,
		parameters=parameters,
		handler=handler,
		label=LABELS[name],
		needs_approval=needs_approval,
	)


def get_tools() -> list[Tool]:
	tools = [
		tool(
			"collections_list",
			"server",
			"List the collections: name, label, url, source (owned, or mapped from a DocType) and template page.",
			collection_tools.list_collections,
			{},
			[],
		),
		tool(
			"collections_get",
			"server",
			"A collection's url, template page and fields (fieldname, label, fieldtype, reqd, links_to).",
			collection_tools.get_collection,
			{"collection": COLLECTION},
			["collection"],
		),
		tool(
			"collections_create",
			"server",
			"Create a collection. It makes its fields and a template page at its url.",
			collection_tools.create_collection,
			{
				"label": {"type": "string", "description": "Plural, such as 'Blog Posts'."},
				"fields": FIELDS,
				"url": {
					"type": "string",
					"description": "Where entry pages live, such as /blog. Defaults to a slug of the label.",
				},
			},
			["label", "fields"],
		),
		tool(
			"collections_change_fields",
			"terminal",
			"Change a collection's fields. Adding and changing run at once. Removing a field deletes its "
			"values, so the user approves that first.",
			actions.apply_change_fields,
			{
				"collection": COLLECTION,
				"add": FIELDS,
				"change": {
					"type": "array",
					"description": "Changes to existing fields: fieldname, and a new label or reqd.",
					"items": {"type": "object"},
				},
				"remove": {
					"type": "array",
					"items": {"type": "string"},
					"description": "Fieldnames to remove.",
				},
			},
			["collection"],
			needs_approval=collection_tools.request_change_fields,
		),
		tool(
			"collections_delete",
			"terminal",
			"Propose deleting a collection, its entries and its template page, or removing a mapped one: the user approves it.",
			actions.apply_delete_collection,
			{"collection": COLLECTION},
			["collection"],
			needs_approval=collection_tools.request_delete_collection,
		),
		tool(
			"collections_map_doctype",
			"server",
			"Show an existing DocType's records on pages, read-only. Managers only.",
			collection_tools.map_doctype,
			{
				"doctype": {"type": "string"},
				"fields": {
					"type": "array",
					"items": {"type": "string"},
					"description": "Fieldnames pages may show.",
				},
				"slug_field": {"type": "string", "description": "name, or a unique field."},
				"published_field": {
					"type": "string",
					"description": "A checkbox field. Leave out to add one.",
				},
				"label": {"type": "string"},
				"url": {"type": "string"},
			},
			["doctype", "fields", "slug_field"],
		),
		tool(
			"collections_list_entries",
			"server",
			"A collection's entries, newest first: name, title, slug, published, modified, and any fields asked for.",
			entry_tools.list_entries,
			{
				"collection": COLLECTION,
				"fields": {"type": "array", "items": {"type": "string"}},
				"filters": {
					"type": "array",
					"description": "Rows of [field, operator, value]. Operators: =, !=, in, like, >, <.",
				},
				"order_by": {"type": "string", "description": "A field, then asc or desc."},
				"limit": {"type": "integer", "description": "Up to 100. Defaults to 20."},
			},
			["collection"],
		),
		tool(
			"collections_get_entry",
			"server",
			"One entry with all its fields. A multi-reference shows as entry names.",
			entry_tools.get_entry,
			{"collection": COLLECTION, "entry": {"type": "string", "description": "The entry's name."}},
			["collection", "entry"],
		),
		tool(
			"collections_save_entry",
			"server",
			"Create an entry, or with entry, change one. Runs at once. values uses fieldnames; published is 0 or 1; "
			"a multi-reference takes entry names. A new entry's slug follows its title unless given.",
			entry_tools.save_entry,
			{
				"collection": COLLECTION,
				"entry": {"type": "string", "description": "Leave out to create an entry."},
				"values": {"type": "object"},
			},
			["collection", "values"],
		),
		tool(
			"collections_delete_entries",
			"terminal",
			"Propose deleting entries: the user approves it.",
			actions.apply_delete_entries,
			{"collection": COLLECTION, "entries": {"type": "array", "items": {"type": "string"}}},
			["collection", "entries"],
			needs_approval=entry_tools.request_delete_entries,
		),
		tool(
			"blog_import_inspect_page",
			"server",
			"Read one page of a blog the user wants to import, for writing a source: its feeds, groups of post "
			"links with a selector each, next page links, meta tags, time tags and the elements that may hold "
			"the post. Use it on the index page, then on one post page.",
			import_tools.inspect_page,
			{"url": {"type": "string"}},
			["url"],
		),
		tool(
			"blog_import_try_source",
			"server",
			"Read the first 3 posts of a source as the import would: title, slug, date, cover, and the start of "
			"the body. For a recipe, also the post link count on the first index page and the next page. Fix "
			"the selectors until every field is right.",
			import_tools.try_source,
			{"source": SOURCE},
			["source"],
		),
		tool(
			"blog_import_start",
			"terminal",
			"Propose importing every post of a tried source into an owned collection, as drafts. The user "
			"approves it. Posts whose slug the collection already has are skipped.",
			actions.apply_start_import,
			{
				"source": SOURCE,
				"collection": {
					"type": "string",
					"description": "The collection's name, from collections_list.",
				},
				"field_map": FIELD_MAP,
				"defaults": DEFAULTS,
				"create_missing": CREATE_MISSING,
			},
			["source", "collection"],
			needs_approval=import_tools.request_start_import,
		),
	]
	if not access.is_mapping_enabled():
		tools = [tool for tool in tools if tool.name != "collections_map_doctype"]
	return tools
