# Decisions

Each decision was made after discussion. Raise a change with the maintainer before you make it.

## Data and pages

| Topic | Decision | Refused |
| --- | --- | --- |
| Page data | Builder's `builder_page_data` hook. Bindings read `builder_collections.entry.<field>` | Generated page scripts. They went stale and broke on `in_preview` |
| DocTypes | Two, `Builder Collection` and `Builder Mapped Collection`, sharing `CollectionBase` | One merged DocType with `mapped_doctype`. Tried, then reverted |
| Owned entries | One table, `Builder Collection Entry`, with the collection's fields in a JSON `data` column. Fields are `Builder Collection Field` rows of the collection (2026-11-19, [json-entries.md](json-entries.md)) | A custom DocType for each collection, with a child DocType for each multi-reference. Each one cost tables, DDL in a web request, and a patch for every standard-field change |
| Template page | The collection makes it (`<url>/:slug`, unpublished, empty), keeps `url`, and is the only writer of its route. It goes with the collection | A page that becomes a template when a block is dropped on it. The page owning the URL |
| Mapping | Read-only. Chosen fields, a unique slug field, and an existing or added (`collection_published`) published field. Edits happen in Desk. Managers only | Creating and editing mapped records from the app |
| Entries in the dashboard | `entries_api.py`, with the user's permissions. Mapped collections still use Frappe's own methods for Bulk Edit, Export and Delete | Frappe's own methods only, used until owned entries moved to one table, where no DocType holds one collection's entries |
| Page reads | One function, `query_page_entries(schema, ...)`: past permissions, collection fields only, published only unless `include_drafts`, draft references dropped | Wrapper classes (`EntryQuery`, `PageEntries`, `PageRead`). Tried, removed |
| `to_frappe_query` | One function that reads top to bottom as one query | Six small functions. Tried, reverted |
| References | Entries store names. Page reads give titles, through the target collection's schema, so the page rules hold. A caller who needs more asks the target collection | Names in page data, which a page showed as ids. Joins such as `tags.entry.title`. They skip the page rules |
| Reference target | `get_links_to(field)` is the one owner. The word is `links_to` | `get_reference_targets`, and the word "target" |
| Collection List template | One "Collection List" template, with a collection picker in the right panel | One template per collection |
| Filters | `=, !=, in, like, >, <` on collection fields, no dotted paths. Published forced last | Full Frappe filters |
| Fields | `update_fields(add, change, remove, order)`. `change` allows label, required and quick filter only | `set_fields` |
| Missing entry | `PageDoesNotExistError` on the live site (404). Never in the editor | A 200 with an empty entry |
| Cache | No cache code. Builder never caches dynamic-route pages, and Frappe does not store their 404s | A `*` hook that clears the website cache |
| Access | System Manager, Website Manager, and app-wide access roles. Access roles read mapped collections | Roles per collection |
| Editor detection | `is_editor_request()`: `for_preview`, or the `get_page_data` call | A Builder change |
| Hooks | Only on collection documents, and the two Builder Page guards | Any `doc_events` `"*"` hook, or anything that runs on every save |
| API shape | `get_collections` rows carry `doctype`. Single endpoints return `as_dict()`. `get_fields` is separate | `describe()`. Removed |
| Desk | No Desk app or apps-screen entry. All UI is in Builder | The Desk app icon and `has_app_permission` |

## The plugin

| Topic | Decision | Refused |
| --- | --- | --- |
| Flow | Webflow's CMS flow: a collection and its fields on one page. No dialogs, except Builder's `confirm`, bulk edit, and the imports | A separate panel view. Settings inside a field row. Popovers beside the row |
| Collection editor | Desk's DocType form builder look: cards, a properties column, Fields and Settings tabs | +, duplicate and × buttons on each card |
| Entries list | Frappe's `@framework/ui` list view, as Desk's. An owned collection's meta comes from `get_entry_meta`, put in the cache key the list view reads | Our own copy of the list controls. A Frappe change to let a caller give the meta |
| Import | One import for every source (blog feed, scrape recipe, CSV, WordPress, Medium): columns map to fields, references match by title, and a check runs before the import starts. Required fields stay required for drafts | Desk's Data Import on `Builder Collection Entry`, which would ask for the fields as one JSON column. A separate CSV import, which could not copy images or match references. Letting an import leave required fields empty, as Webflow does |
| Collections list | Our own copy of Desk's controls, because the list joins two DocTypes | Frappe's controls, which cannot read joined fields |
| Saved list layout | Sort and customized columns, per user, in Frappe's user settings | Saved filters. Browser storage |
| Loading | One spinner. No skeletons | Skeleton rows, used first |
| Bundled libraries | Builder shares only `builder`, `vue`, `pinia`, `frappe-ui`, `frappe-ui/editor` and `frappe-ui/list`. The app bundles `@framework/ui` and `vuedraggable` | Builder sharing `@framework/ui` and `vuedraggable`. Too narrow for Builder's promise to plugins |
| Images | Upload, drop or Remove. No address box | Typing an image URL. Exporting Builder's `ImageUploadInput`. Builder's `BackgroundHandler`, which edits the selected block's CSS |
| Entry preview | The form's values before Save. Fill by default. Hidden until turned on | Saved values only |
| Preview entry | An Entry panel in the editor's left bar that picks the entry, as Builder's URL Variables do, and edits it beside the canvas | An eye and a pencil in the editor toolbar, with an Edit entry dialog over the canvas |
| Live updates | Frappe's `list_update` per DocType room, in every view. Owned entries share the `Builder Collection Entry` room | A page reload after each change |

## Bob

| Topic | Decision | Refused |
| --- | --- | --- |
| Approvals | Only deletes ask: a collection, entries, or removed fields | Approval for every lasting change |
| Tools | `collections_` tools through the app's workspace (`builder_agent_workspace`) | `create_doctype` or `run_python` for collections |
| Where | A floating, draggable Bob button on the whole dashboard | None recorded |
