---
name: builder-collections
description: Manage Builder Collections on a Frappe site that runs the builder_collections app. Use to create collections and change their fields, add and edit entries, show entries on pages (a template page for each entry, Collection Lists on any page) and import a blog. Use with the frappe-builder skill, which covers the pages themselves.
---

# Builder Collections

A collection is a set of entries that Builder pages show, such as blog posts or team members. Every collection has a `label` (plural, such as "Blog Posts"), a `url` (such as `/blog`), a `template_page` (the Builder Page that shows one entry at `<url>/<slug>`) and `fields`.

There are two kinds:

- **Owned**: a `Builder Collection`, named `Collection <label>`. Its entries are `Builder Collection Entry` documents.
- **Mapped**: a `Builder Mapped Collection` shows the records of an existing DocType, read-only. Its name is the DocType's name. Only a manager maps, and a site with `builder_collections_disable_mapping` set (frappe.page sets it) refuses new mappings.

Use the methods below, through `call_method` or POST `/api/method/<method>`. Do not create or change the collection DocTypes as documents: creating a collection also makes its template page and its fields, and an entry keeps its fields in one JSON column. All methods check the user's permissions.

## 1. Collections

Methods are in `builder_collections.api`.

- `get_collections()`: every collection the user can read. Each row's `doctype` tells owned (`Builder Collection`) from mapped.
- `get_collection(collection)`: one collection. `get_fields(collection)`: its fields, with `fieldname`, `label`, `fieldtype`, `reqd`, `options`, and `links_to` for a reference.
- `create_collection(label, fields, url)`: an owned collection, its fields and its template page. `url` defaults to a slug of the label. Each field is `{"label", "fieldtype", "reqd", "options"}`.
- `update_fields(collection, add, change, remove, order)`: `add` takes new fields. `change` takes `{"fieldname", ...}` with a new `label`, `reqd` or `in_standard_filter` only. To change a type, remove the field and add a new one. `remove` takes fieldnames.
- `update_collection(collection, label, url)`: a new URL also moves the template page.
- `delete_collection(collection)`: deletes the collection, its entries and its template page. It is refused while another collection has a reference to this one.

**Fields.** Every owned collection has `title` (required), `slug` (required, unique in the collection) and `published` (a Check). Do not add them. A field's name is its label in snake case. The names `url`, `title`, `slug`, `published` and Frappe's standard columns (`name`, `owner`, `modified` and the others) are taken. The field types are:

| fieldtype | Holds |
| --- | --- |
| `Data` | Plain text |
| `Small Text` | Long text |
| `Text Editor` | Rich text (HTML) |
| `Attach Image` | An image URL |
| `Date`, `Int`, `Check` | A date, a number, 0 or 1 |
| `Link` | One entry of another collection: `options` is that collection's name |
| `Table MultiSelect` | Several entries of another collection: `options` is that collection's name |

## 2. Entries

Only an owned collection's entries change here. A mapped collection's records change in Desk. Methods are in `builder_collections.entries_api`.

- `get_entries(doctype, fields, filters, order_by, start, limit)`: `doctype` is the collection's name. `filters` are rows of `[field, operator, value]` with `=`, `!=`, `in`, `like`, `>` or `<`. `order_by` is a field, then `asc` or `desc`.
- `get_entry_count(doctype, filters)` and `get_entry(collection, name)`.
- `save_entry(collection, entry)`: `entry` holds values by fieldname. Without `name` it makes a new entry, and then `title` and `slug` are required. With `name` it changes that entry. Send the `modified` value you read, so a save over someone else's change fails instead of overwriting it.
  - `published` is 0 or 1. A new entry is a draft until `published` is 1.
  - A `Link` takes an entry's name. A `Table MultiSelect` takes a list of entry names. `get_reference_entries(collection)` gives the names a reference can pick.
- `update_entries(collection, names, values)`: the same values on many entries.
- `delete_entries(collection, names)`.

## 3. Pages

Edit pages as the frappe-builder skill says. Write no data script for collection data: the app gives it to pages.

**The template page** shows the entry whose slug is in the address, `<url>/<slug>`. A block shows a field through the key `builder_collections.entry.<fieldname>`. A reference shows its entry's title. The live site shows published entries only, and a draft or unknown slug gives a 404. The editor and the preview show drafts too, and with no slug they show the newest entry.

**A Collection List** shows entries on any page. It is a repeater block whose `dataKey` holds the list's options:

```json
{
  "isRepeaterBlock": true,
  "dataKey": {
    "key": "builder_collections.lists.collection_blog_posts_k3x9q1",
    "comesFrom": "dataScript",
    "builder_collections": {
      "collection": "Collection Blog Posts",
      "limit": 6,
      "filters": [["category", "=", "news"]],
      "fields": ["cover", "title", "summary"]
    }
  }
}
```

- Give each list its own key: `builder_collections.lists.` and a name with a random end. Two lists with one key share their entries.
- Inside the repeater, a key names a field of one entry, and `url` is that entry's page.
- A list gives newest entries first. `limit` is 1 to 200. Filters work as in `get_entries`.

To see an entry on its template page before you save it, call `builder_collections.api.get_entry_preview_html(collection, entry)`.

## 4. Importing a blog

Import only a blog that the user owns or may copy. Methods are in `builder_collections.api`.

1. `preview_import(source)` with `{"type": "feed", "url": ...}`. The URL may be the blog's address: the app finds its feed, or works out a scrape recipe from the page that lists the posts. It returns the `source` it used, its `columns` and `sample_records`. Check that title, body and date are right in every sample.
2. `start_import(source, collection, field_map, defaults, create_missing)` imports every post as a draft, in the background. Without `collection`, give `label`, and it makes a new collection with a field for each column. Posts whose slug the collection has already are skipped, or updated with `update_existing` true. `rerun_import(name)` tries again what failed.

## Ask the user first

These delete or replace data. Tell the user what will go and wait for a yes:

- `delete_collection`, and `delete_entries`.
- `update_fields` with `remove`: it deletes that field's values in every entry.
- `start_import`: it adds many entries.

## Traps

- A new entry is a draft. Its page gives a 404, and Collection Lists leave it out, until `published` is 1.
- A change to the template page or to a list's options is in the page's draft until the page is published.
- `update_collection` with a new `url` moves every entry's address.
