# Pages

Pages get entries through Builder's `builder_page_data` hook. The app writes no page data scripts. Blocks bind to keys under `builder_collections`, because Builder gives each app's data under the app's name.

| Key | Where | Holds |
| --- | --- | --- |
| `builder_collections.entry.<field>` | A collection's template page | One field of the entry at the page's address |
| `builder_collections.lists.<key>` | Any page with a Collection List | The list's entries. Inside the repeater, a key names a field of one entry, and `url` is the entry's page |

## The hook

`collections/page_data.get_page_data(page)` runs for every page that Builder renders, in the editor, in the preview, and on the live site.

1. If the page is a template page, it adds `entry`.
2. If the page's blocks hold a Collection List, it adds `lists`.
3. With neither, it returns None, so other pages pay one string check and one lookup.

### The template page's entry

`get_page_entry(collection, in_editor)`:

- **Live site.** The entry whose slug is the URL's `slug`, published only. No entry gives `PageDoesNotExistError`, which Builder shows as a 404. Frappe does not store a 404, and Builder never caches a dynamic-route page, so the app has no cache code.
- **Editor and Preview.** Drafts are included. With no slug, the newest entry shows, so the canvas has data while the user designs.
- **Entry preview.** When `frappe.flags.builder_collections_preview_entry` is set, that entry is the answer (see [The entry preview](#the-entry-preview)).

### Editor requests

`is_editor_request()` tells the editor from the live site:

- Builder sets `request.for_preview` for the Preview and for thumbnails.
- The editor canvas asks through `get_page_data`, so `form_dict.method == "get_page_data"`.

Both paths check read permission on the Builder Page first, so drafts reach editors only. A Builder flag for the canvas would be cleaner. That needs a Builder change, which has not been asked for.

## Page reads

A page read goes past the user's permissions, because most visitors are Guests. So every page read goes through one function, with strict rules.

`collections/page_entries.query_page_entries(schema, fields, filters, order_by, start, page_length, include_drafts=False)`:

- Each entry has `name`, `title`, `slug`, `published` and `modified`, plus the fields asked for. These are collection words. A mapped `User` gives `full_name as title`, for example.
- A reference comes back as the title of its entry, such as `"Ankush"`, and a multi-reference as a list of titles, such as `["News", "Tech"]`. The entry still stores names. `show_reference_titles` reads the target collection once for each reference field. A Link outside the collections, such as `User`, stays a name.
- Without drafts, it adds `published = 1` last, so no caller filter can undo it.
- Without drafts, it also drops references to draft entries. A post whose tags are `["a1", "c3"]`, where `c3` is a draft, gets `["News"]`. A Guest never learns that a draft exists, not even its title.

`collections/query.to_frappe_query(schema, ...)` checks the query and builds the arguments for `schema.get_entries`: `frappe.get_all` for a mapped collection, `Builder Collection Entry` for an owned one. It reads top to bottom as one query, on purpose.

| Part | Rule |
| --- | --- |
| Fields | The collection's own fields and the collection words only. A mapped collection gives only its `mapped_fields`. No dotted paths, such as `author.email` |
| Filters | `[field, operator, value]`, or `{field: value}`. Operators `=`, `!=`, `in`, `like`, `>`, `<` |
| Sort | A field, then `asc` or `desc` |
| Page length | 1 to 200 |

Bob's `collections_list_entries` uses the same function with `published_only=False`, then `schema.get_entries(query, ignore_permissions=False)`, which keeps the user's permissions.

Known gap: a Builder user who cannot read a collection can still publish a page that lists it. The TODO in `query_page_entries` says to check this on publish.

## Collection Lists

A Collection List is a block template from the plugin (see [plugin.md](plugin.md#collection-list)). The server sees only blocks.

**The block.** The list's repeater keeps its data key and its options side by side:

```json
{
  "isRepeaterBlock": true,
  "dataKey": {
    "key": "builder_collections.lists.collection_blog_posts_k3x9q1",
    "comesFrom": "dataScript",
    "builder_collections": {
      "collection": "Collection Blog Posts",
      "layout": "grid",
      "limit": 6,
      "filters": [["category", "=", "news"]],
      "fields": ["cover", "title", "summary"]
    }
  }
}
```

The key ends in a random part, and the plugin makes a new key each time the entries change. So a copied list with other options never shares data with the first one.

**The read.** `get_entry_lists(page, in_editor)`:

1. Takes `draft_blocks` in the editor, so the canvas shows lists as they are built, and `blocks` on the live site.
2. Skips the parse when the JSON has no `builder_collections.lists.`.
3. `find_entry_lists` walks the whole block tree and collects each list's key and options.
4. `get_list_entries(options, include_drafts)` runs one `query_page_entries` per list, newest first, and adds each entry's `url` (`<collection url>/<slug>`).

A "like" filter typed without `%` matches anywhere, as in the dashboard (`to_filter`).

Not supported yet: a sort other than newest first, and lists inside a Builder Component, because the hook reads only the page's own blocks.

## Template page blocks

The plugin makes these blocks (`plugin/src/editor/entryBlocks.ts`). The server does not know about them. It only gives the data.

- **Entry Details.** A column with one block per shown field, in field order. A new template page starts with it: `make_template_page` builds the same block on the server.
- **One field.** The Insert panel's "Fields" group has one template per shown field.
- **Which fields show.** Data, Small Text, Text Editor, Attach Image, Date and Int. Not the slug, not Check, and not references. A page can still bind a reference, which gives its title.
- **Bindings.** A text block binds `innerHTML` to `builder_collections.entry.<field>`. An image binds `src`. The title is an `h1`.
- **Rich text** uses Builder's HTML block (`originalElement: "__raw_html__"`), because the editor draws bound HTML only there.
- **Empty fields.** Builder shows a block's own text, here the field's label, when its value is empty. So each block has a `visibilityCondition` on its own field, and hides on the live site and in previews when the field is empty. Numbers have no condition, because 0 would hide. Pages filled before this have no condition.

## Drafts and publishing

| Where | Sees |
| --- | --- |
| Live site | Published entries of a published template page. Draft references are dropped |
| Builder's Preview and the editor canvas | Drafts too |
| The dashboard | Every entry the user can read, through Frappe |

An entry is published when its published field is 1: `published` for an owned collection, the chosen Check or `collection_published` for a mapped one.

## The entry preview

The entry form can show the template page with the form's values before Save. `api.get_entry_preview_html(collection, entry)` calls `collections/entry_preview.get_entry_preview_html`:

1. Checks read permission on the template page.
2. Shapes the entry as a page read gives it (`get_preview_entry`), with references as titles, and puts it in `frappe.flags.builder_collections_preview_entry`.
3. Replaces `form_dict` with `slug` only. Builder quotes every request argument into the page's query string, and `entry` is a dict. A new entry previews with an empty slug, because `None` cannot be quoted.
4. Renders the page as Builder's `get_page_preview_html` does, with `for_preview` set, but queues no thumbnail, because this runs while the user types.

## Live updates from page changes

Builder writes a page's draft with `frappe.db.set_value`, which sends no update. The Builder change on `plugin-cms-dev` adds `notify_page_update(page_id)`, which sends `list_update` for the `Builder Page` after commit. The plugin's entry preview listens to it, so it renders again when the template page changes in the editor or through Bob. See [plugin.md](plugin.md#live-updates).
