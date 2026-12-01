# Collections

An owned collection is named `Collection <label>`. A mapped collection is named by the DocType that holds its entries. Callers never name a table. They find a collection through the registry, and the registry looks in both collection DocTypes.

## Two DocTypes, one base

| DocType | Controller | Entries live in |
| --- | --- | --- |
| `Builder Collection` | `BuilderCollection` | `Builder Collection Entry`, one table for the entries of every owned collection |
| `Builder Mapped Collection` | `BuilderMappedCollection` | A DocType that already exists. The row's name is that DocType's name |

Both controllers extend `CollectionBase` (`collections/collection.py`). It owns what every collection has:

- `label`, `url` and `template_page`.
- `fields`: the fields pages may show, as dicts with `fieldname`, `label`, `fieldtype`, `reqd`, `options`, `in_standard_filter`, and `links_to` for a reference.
- `update_fields(add, change, remove, order)`: checks write permission, asks the schema, then calls `notify_update()` so open views reload (see [plugin.md](plugin.md#live-updates)).
- The lifecycle:
  - `validate` normalizes the URL (`blog`, `/blog/` and ` /Blog ` all become `/blog`) and moves the template page when the URL changes.
  - `after_insert` makes the template page first, with Entry Details for the collection's fields, then calls `make_schema()`. A mapped schema can add a Custom Field, which runs DDL and commits. If the page is refused, nothing is left behind.
  - `on_trash` clears `template_page`, deletes the page, then deletes the schema.
  - An owned collection's `on_trash` first deletes its imports. It refuses while one of them is queued or running, because that import would write into a deleted collection.
  - It also deletes every user's list settings of the collection (columns and sort, in `__UserSettings`), so a new collection with the same name starts with the default columns. A mapped collection keeps them, as Desk keeps its own settings for that DocType in the same row.
- `assert_name_free()`: a name must not be in both tables.

Each kind gives its own `schema` property, `make_schema()` and `entry_doctype`, the DocType that holds its entries.

### Owned: `BuilderCollection`

- `BuilderCollection.create(label, fields, url)` is the only way to make one. The fields come as the collection editor sends them, through `flags.fields`.
- `before_insert` turns them into `entry_fields` rows (child table `Builder Collection Field`). These rows are the collection's only schema.
- `autoname` sets `Collection <label>`.
- `make_schema()` does nothing. A collection makes no DocType, no table and no DDL.

### Mapped: `BuilderMappedCollection`

- `BuilderMappedCollection.map(doctype, fields, slug_field, published_field, label, url)`. Only a manager maps. A site with `builder_collections_disable_mapping` set in its config (frappe.page sets it in `common_site_config.json`) refuses every new mapping: the plugin hides **Map a DocType**, Bob loses `collections_map_doctype`, and the API and the DocType refuse it. Existing mapped collections keep working.
- `mapped_fields` (child table `Builder Mapped Collection Field`) holds the fieldnames that pages may show.
- `before_validate` checks the mapping on insert, through `MappedSchema.validate()`.
- `make_schema()` adds a `collection_published` Custom Field when no published field is given. Deleting the collection removes that field, and the records stay.

## The registry

`collections/registry.py` is the only code that knows there are two tables.

| Function | Gives |
| --- | --- |
| `get_collection(name)` | The collection document. Checks read permission. Raises `DoesNotExistError` for an unknown name |
| `get_collections()` | Every collection the user can read, sorted by label. Each row has `doctype`, which tells owned from mapped |
| `is_collection(name)` | Whether a name is a collection |
| `find_collection(page)` | The `doctype`, `name` and `label` of the collection whose template page this is |
| `get_collection_for_page(page)` | The cached collection document for a template page, or None |

## Schemas

`collections/schema.py` has two classes with the same interface: `name`, `fields`, `title_field`, `slug_field`, `published_field`, `is_editable`, `get_entries(query, ignore_permissions)`, `count_entries(filters, ignore_permissions)`, `get_titles(names, published_only)`, `update_fields()` and `delete()`. Code that reads entries uses only this interface, so it works for both kinds.

### `OwnedSchema`

Every owned collection has three standard fields: `title` (Data, required), `slug` (Data, required, unique in the collection) and `published` (Check). They cannot change or go. They are columns of `Builder Collection Entry`. `fields` gives them first, then the `entry_fields` rows.

**Field types.** `Data`, `Small Text`, `Text Editor`, `Attach Image`, `Date`, `Int`, `Check`, `Link` and `Table MultiSelect`. The plugin shows them as Plain text, Long text, Rich text, Image, Date, Number, Switch, Reference and Multi-reference (`FIELD_KINDS` in `plugin/src/collections.ts`).

**Field names.** A field's name is its label, slugified with `_`. The names `url`, `title`, `slug`, `published` and Frappe's standard columns (`name`, `owner`, `creation`, `modified` and the others) are taken. `url` is taken because a Collection List gives each entry its page address as `url`.

**`update_fields(add, change, remove, order)`** changes the `entry_fields` rows in one save of the collection:

1. `remove` pops the rows. Standard fields are refused.
2. `change` may set only `label`, `reqd` and `in_standard_filter`. A change of type needs a remove and an add.
3. `add` makes new rows. A reference gets a quick filter by default.
4. `order` names saved fields by fieldname and new fields by the `key` the client sent with them. Fields that `order` leaves out stay first.
5. After the save, one statement removes each removed field's key from the `data` of every entry of the collection (`JSON_REMOVE` on MariaDB, `data::jsonb - key` on Postgres).

**List settings.** `get_entry_meta` (see [The entries API](#the-entries-api)) gives the list view `title_field = "title"`. Title, slug and published are "In List View". Title and every reference are "In Standard Filter".

**Delete.** `delete()` refuses while another owned collection has a reference to this one, because a reference to a deleted collection refuses every save of the entries that hold it. Then it deletes the collection's entries in one statement.

### `MappedSchema`

It never changes the DocType or its records. `update_fields` always refuses ("Change the fields of X in Desk").

`validate()` refuses:

- a collection DocType, a DocType that is a collection already, a child table, or a Single.
- fieldnames that the DocType does not have.
- a slug field that is not `name` and not unique, because each URL must find one record.
- a published field that is not a Check.

`title_field` is the DocType's own title field, or the slug field.

## References

A reference stores entry names only. A page read gives their titles (see [pages.md](pages.md#page-reads)). A caller who needs more asks the target collection.

- A **reference** is a field of type `Link` whose `options` is the target collection. An owned entry keeps the name in `data`.
- A **multi-reference** is a field of type `Table MultiSelect`. An owned entry keeps a list of names in `data`. A mapped DocType keeps child rows: its child DocType has one Link field, and `MultiReference` (`collections/references.py`) turns the rows into a list of names. `is_reference_table(field)` tells the two apart.
- `get_links_to(field)` is the one owner of "which collection does this field point to". It gives None for other fields and for Links outside the collections, such as `User`. The word is `links_to`, everywhere.

## Entries of an owned collection

`Builder Collection Entry` (autoname `hash`) holds the entries of every owned collection.

| Column | Holds |
| --- | --- |
| `collection` | The collection. It cannot change after insert |
| `title`, `slug`, `published` | The standard fields |
| `data` | JSON: each other field's value, by fieldname |

`on_doctype_update` adds a unique index on `(collection, slug)` and an index on `(collection, published, modified)`. In a frappe-sdmt cell, both start with `tenant`.

**The entry, flat.** `set_values(values)` puts title, slug and published in their columns and every other key in `data`. `as_entry()` gives one flat dict: name, the standard columns, and each field by its fieldname. The API, Bob and the import use these two, so no caller sees `data`.

**Checks on save.** Frappe checks a DocType's fields, but not the keys inside a JSON field. `validate` does the same checks for them (`collections/entry_data.py`):

1. A key that is not a field of the collection is refused.
2. A missing required value is refused with Frappe's words: "Error: Value missing for Collection Blog Posts: Author".
3. Each value is kept in its field's type. Int and Check are 0 when empty, as Frappe stores them. A Date is an ISO date. A Data value over 140 characters is refused.
4. Data, Small Text and Text Editor values with HTML go through Frappe's `sanitize_html`, as Frappe does on save. Without this, a script in an entry could run on a public page.
5. Each reference must name an entry of its target collection, one query for each reference field.

A slug that another entry of the same collection has is refused ("Slug must be unique").

**Delete.** `on_trash` refuses to delete an entry that a reference or a multi-reference of another entry holds, as Frappe refuses to delete a record that a Link holds.

**Queries.** `collections/entries.py` reads the table. Callers name fields as fields of the collection. A standard column goes to Frappe's query builder, with the user's permissions when asked. A key of `data` is read with the database's JSON functions: `JSON_UNQUOTE(JSON_EXTRACT(...))` on MariaDB, `->>` on Postgres. An Int or a Check compares as a number. A filter or a sort on a key of `data` cannot use an index, so it reads every entry of the collection that the other filters leave.

## The template page

`collections/template_page.py`. The collection is the only writer of its page's route.

- `make_template_page(label, url)` makes an empty, unpublished page at `<url>/:slug`. Entries get live addresses only after someone publishes the page.
- `move_template_page` and `delete_template_page` set `flags.changed_by_collection`.
- Two `Builder Page` hooks refuse every other change. `guard_route` (validate) refuses a route change. `guard_delete` (on_trash) refuses a delete. Each message tells the user to make the change in the collection.

## Access

`collections/access.py`.

| Who | Can |
| --- | --- |
| System Manager, Website Manager (`FIXED_ROLES`) | Everything, and are the managers |
| access roles | Create collections, and use every owned collection. Read mapped collections |
| Managers only | Set the access roles. Map a DocType |

- The access roles are the DocPerms with `create` on `Builder Collection`. `get_access_roles()` reads the rows, not the meta, because the meta leaves out Custom DocPerm during an install or a patch.
- `set_access_roles(roles)` writes them, then `sync_all_collections()` gives them full access on `Builder Collection Entry` and read access on `Builder Mapped Collection`, so Frappe checks them on every entry.
- A `Custom DocPerm` hook runs the same sync, because Desk's Role Permission Manager can change the roles too.
- Only standard, enabled, non-automatic roles can be access roles.
- `CollectionsAccess(user).as_dict()` gives `is_manager` and `can_create`, and for a manager the current and assignable roles.

There is no roles UI yet. `set_access_roles` is in the API only.

## The API

`api.py`. Every method is type-annotated (`require_type_annotated_api_methods`). Requests use JSON bodies.

| Method | Does |
| --- | --- |
| `get_collections()` | Every readable collection, with `doctype` |
| `get_collection(collection)` | One collection, `as_dict()` |
| `get_fields(collection)` | The fields pages may show |
| `get_list_entries(collection, limit, filters)` | A Collection List's entries for the canvas, drafts included |
| `get_entry_preview_html(collection, entry)` | The template page rendered with an unsaved entry (POST) |
| `create_collection(label, fields, url)` | A new owned collection (POST) |
| `map_doctype(doctype, fields, slug_field, published_field, label, url)` | A new mapped collection (POST) |
| `update_collection(collection, label, url)` | Rename or move a collection (POST) |
| `update_fields(collection, add, change, remove, order)` | Change the fields (POST) |
| `delete_collection(collection)` | Delete it (POST) |
| `get_mappable_doctypes()`, `get_doctype_fields(doctype)` | Choices for Map a DocType. Managers only |
| `get_access()`, `set_access_roles(roles)` | Access and roles |

## The entries API

`entries_api.py`. The dashboard reads and writes entries here, with the user's permissions. No DocType holds one owned collection's entries, so Frappe's own methods (`frappe.client.*`, `frappe.desk.reportview.*`) cannot reach them. The list and count also take a mapped collection and read its DocType through `frappe.get_list`, as Desk does. Every other method takes an owned collection only.

| Method | Does |
| --- | --- |
| `get_entry_meta(collection)` | The collection's fields in the shape of Frappe's `getdoctype`, for the list view. A reference keeps its collection as `options`, which `search_link` searches. A multi-reference is left out |
| `search_link(doctype, txt, …)` | Overrides Frappe's `frappe.desk.search.search_link` (`override_whitelisted_methods`). An owned collection's name as the DocType searches its entries by title, with the user's permissions. Every other search goes to Frappe unchanged. A list's reference filter needs it, as `@framework/ui`'s pickers drop a field's `link_filters`. TODO: move upstream, then remove it |
| `get_entries(doctype, fields, filters, order_by, start, limit)` | A page of the entries list. It takes what a list resource sends, with `doctype` for the collection |
| `get_entry_count(doctype, filters)` | The count for the list footer |
| `get_entry(collection, name)`, `save_entry(collection, entry)` | The entry form. A save with an older `modified` is refused, as in Desk (POST) |
| `delete_entries(collection, names)`, `update_entries(collection, names, values)` | Delete and Bulk Edit (POST) |
| `export_entries(collection, fields, names)` | A CSV of the chosen entries, for Export |
| `get_reference_entries(collection)`, `get_entry_titles(collection, names)` | What a reference input can pick, and the titles a list shows for references |
