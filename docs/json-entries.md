# Proposal: JSON entries for owned collections

Status: built on 2026-11-19, not committed. How it works now is in [collections.md](collections.md#entries-of-an-owned-collection). This page keeps the reasons and the measurements. The prototype is in `prototypes/json_entries/`. The frappe-sdmt changes that it needs are made, on the frappe-sdmt branch `cell-shared-table-reads` (see [The frappe-sdmt changes](#the-frappe-sdmt-changes)).

What the build does differently from this proposal:

- An owned collection keeps its name, `Collection <label>`, so routes, references, Bob's tools and saved list settings stay the same.
- The entries list keeps Frappe's `@framework/ui` controls. The app gives them the collection's fields as DocType meta (`get_entry_meta`).
- Writes go through `entries_api.py`, not `frappe.client`, so the form sends the flat entry it shows.
- Import is a CSV file picker in the plugin. Desk's Data Import cannot fill the keys of `data`.
- The old tables stay after the move. A later release drops them.

## The problem

An owned collection makes a custom DocType, `Collection <label>`, and one more child DocType for each multi-reference. In a frappe-sdmt cell, each custom DocType is a real table in the site schema `t_<tenant>`, with a tenant column, row-level security, a policy, a primary key and a unique `slug` index.

That gives four costs that grow with the number of sites:

1. Each collection adds tables to the Postgres catalog. Phase 5 of frappe-sdmt measured 154,230 `pg_class` rows and 1.2 GB for 10,000 site schemas with 3 tables each.
2. Each create, field change and delete runs DDL in a web request. `sql_ddl` commits first, so a failure can leave part of the work saved.
3. A change to the standard fields needs a patch that saves every collection DocType of every site.
4. A role change saves every collection DocType (`sync_all_collections`).

Mapped collections do not have these costs and do not change.

## The proposal

Keep every entry of every owned collection in one standard DocType that the app ships, `Builder Collection Entry`. Keep each collection's fields as rows on the collection.

### Data model

`Builder Collection Entry` (standard, autoname `hash`):

| Field | Type | Notes |
| --- | --- | --- |
| `collection` | Link to `Builder Collection` | Required. Never changes after insert |
| `title` | Data | Required |
| `slug` | Data | Required. Unique with `collection` |
| `published` | Check | |
| `data` | JSON | The collection's own fields, by fieldname |

Indexes, made in `after_install` and `after_migrate`:

- `unique (collection, slug)`. In a cell, frappe-sdmt makes it `(tenant, collection, slug)`.
- An index for list reads, `(collection, published, modified)`. In a cell, frappe-sdmt makes it `(tenant, collection, published, modified)`.

`data` is `jsonb` on Postgres, because frappe-sdmt stores every JSON field as `jsonb`.

`Builder Collection` gets a child table, `Builder Collection Field`:

| Field | Type |
| --- | --- |
| `fieldname` | Data |
| `label` | Data |
| `fieldtype` | Select: the 9 field types of today |
| `reqd` | Check |
| `in_standard_filter` | Check |
| `links_to` | Link to `Builder Collection`, for a reference or multi-reference |

These rows are the only schema of an owned collection. Nothing else keeps a copy.

### What changes in each module

| Module | Today | With JSON entries |
| --- | --- | --- |
| `BuilderCollection` | Named `Collection <label>`. Makes a DocType after insert | Named by label (or hash). Makes no DocType. The fields are its child rows |
| `OwnedSchema` | Makes, changes and drops a DocType | Reads and writes `Builder Collection Field` rows. `update_fields` is one save of the collection. `delete` deletes the collection's entries |
| `MappedSchema` | No change | No change |
| `to_frappe_query` | Arguments for `frappe.get_all` | Stays for mapped collections. Owned collections get a `frappe.qb` query, because `get_all` cannot filter on a key inside `data` |
| `query_page_entries` | `get_all` on the collection DocType | Asks the schema for the rows. Flattens `data` into the entry, so pages still read `builder_collections.entry.<field>` |
| References | A Link, or a child DocType with one Link | Entry names inside `data`: a string, or a list of strings. No child DocTypes |
| Draft references | One query for each reference field, on the target DocType | One query on `Builder Collection Entry` for all names: `name in (...) and published = 1` |
| `access.py` | Copies the access roles onto each collection DocType | Copies them onto `Builder Collection Entry` once. No loop over collections |
| `drop_doctype` | Raw `DROP TABLE` | Gone |

### Entry validation

Frappe validates DocFields. It does not look inside a JSON field, so `BuilderCollectionEntry.validate` must do this itself:

1. Refuse a key that is not a field of the collection.
2. Refuse a missing required value.
3. Change each value to its type: `Int` to int, `Check` to 0 or 1, `Date` to an ISO date. Refuse a value that does not change.
4. Sanitize `Text Editor` values with Frappe's HTML sanitizer, as Frappe does for a Text Editor DocField. Without this step, a rich text value is an XSS risk on public pages.
5. Check that each reference names an entry of the `links_to` collection. This is one query for all references of the entry.

The field list is the schema. The app does not need JSON Schema documents or the `jsonschema` package for these five checks.

### Field changes

- Add a field: append a row. No DDL.
- Change label, required or quick filter: change the row. No DDL.
- Remove a field: delete the row, then remove the key from the collection's entries with one `UPDATE ... SET data = data - 'key'`.
- Reorder: change `idx`.

### Deleting

- Deleting a collection deletes its entries in one statement, after the same "is anything linking here" check as today. The check now reads `Builder Collection Field.links_to`.
- Deleting an entry must remove its name from the `data` of entries that reference it, or the page reads must drop unknown names. The page reads already drop draft names, so they can drop missing names in the same step.

### The dashboard and Bob

Writes can stay on Frappe's methods: `frappe.client.insert` and `frappe.client.save` with `doctype: "Builder Collection Entry"`, `collection`, `title`, `slug`, `published` and `data`. That keeps the decision "entries through Frappe's own methods" for writes.

Reads cannot stay on `@framework/ui`'s list view, because its columns come from DocType meta and the keys in `data` are not meta fields. The entry list needs one app method, `get_entries(collection, fields, filters, order_by, start, page_length)`. It uses the user's permissions and returns flat rows. The list screen uses the app's own list controls (`plugin/src/list/`), as the collections list does today.

Live updates join one room, `Builder Collection Entry`, and reload when a changed name is in the list or a new entry comes in.

Bob's entry tools change `frappe.get_doc(collection.name, ...)` to `frappe.get_doc("Builder Collection Entry", ...)`, and nest the values under `data`.

### Moving existing collections

Follow the frappe-sdmt rule: expand, backfill, switch, contract.

1. Expand: ship the new DocTypes. Old collections keep working.
2. Backfill: a patch, safe to run again, copies each old collection's fields into `Builder Collection Field` rows and its entries into `Builder Collection Entry`. Names stay the same, so references stay valid. The patch stops loudly if a name is already used by another entry.
3. Switch: the code reads and writes only the new tables.
4. Contract: a later release drops the old DocTypes and tables.

Files keep working. An `Attach Image` File gets `attached_to_doctype = "Builder Collection Entry"` in the backfill.

## Questions the prototype answers

1. Does a collection stop costing catalog rows and DDL time?
2. Are page reads (slug lookup, a published list, a filter on a field in `data`, draft references) fast enough?
3. `json` or `jsonb` for `data`?
4. Which index serves list reads in a shared table where many sites use the same collection name?

## Prototype results

The prototype ran on 2026-11-19 on the `sdmt` bench, on a scratch cell site and in a scratch database with a shared table for 1,000 sites. The full tables and the raw output are in [`prototypes/json_entries/README.md`](../prototypes/json_entries/README.md).

1. **Catalog and DDL.** Today a collection adds 6.7 Postgres relations and takes 147 ms to create, 140 ms to add a field, 115 ms to remove one, and 74 ms to delete. In the entry table, a collection adds no relations and takes 1 ms to create. Field changes are row changes.
2. **Page reads on one site.** The entry table is as fast as today or faster: 0.25 ms for a slug lookup against 0.99 ms, and 0.19 ms for a list against 1.45 ms.
3. **`json` or `jsonb`.** `jsonb`. Its filters are up to 5 times faster. Removing a field from 5,000 entries takes 60 ms with one `jsonb` `UPDATE`. The prototype's `json` case saved each entry and took 8.9 s. A SQL cast to `jsonb` in the `UPDATE` would probably be faster, but it was not measured. At the time, Frappe declared JSON fields as `json`, and a DocType save turned a `jsonb` column back into `json`. frappe-sdmt change 3 fixes this.
4. **Shared table, as the cell was on 2026-11-19.** Slow. The site roles' policy, `site_rows`, compared `tenant` in collation `C`, so Postgres did not use `tenant` in any index. A slug lookup took 8 to 13 ms and a draft-reference check 137 to 205 ms, because each read scanned all 1,000 sites' rows. With a policy in the default collation, the same reads took 0.07 to 0.2 ms. frappe-sdmt change 1 fixes this.

## The frappe-sdmt changes

The entry table is a shared table, so it needed three changes in frappe-sdmt. They are made, one commit each, on the frappe-sdmt branch `cell-shared-table-reads` (2026-11-19). The branch is pushed but not merged into `develop`. The decision is ADR 0025 in frappe-sdmt's local `docs/`.

| Change | Commit | Why |
| --- | --- | --- |
| 1. `site_rows` compares in the default collation: `tenant = (select frappe_cell.site_tenant_for_role(current_user))::text collate "default"` | `faf7c34` | `site_tenant_for_role` takes a `name`, so its result had collation `C`. An index in the default collation cannot serve that comparison, so `tenant` was never an index condition |
| 2. Every btree index of a cell table starts with `tenant`, not only unique ones | `dddaf2e` | A list index without `tenant` scanned other sites' rows for a large site (46 ms) |
| 3. The `JSON` field type is `jsonb` on Postgres | `002ca6a` | Schema sync turned a `jsonb` column back into `json` |

Change 1 does not change which rows a site sees. Both collations are deterministic, so equality compares bytes in both. frappe-sdmt's isolation tests (41) and site-role attack tests (23) pass with it. It changes the policy of every shared table, so it still needs a security review before it goes into `develop`.

Reads on `cell17` (1,000 sites, Frappe only) as one site's role, before and after changes 1 and 2:

| Read | Before | After |
| --- | --- | --- |
| `tabUser` lookup of Administrator | 996 index entries removed by the filter | `tenant` and `name` in the index condition, none removed |
| `tabHas Role` rows of Administrator | 28,913 index rows for 29, 1,147 pages | 29 index rows, 93 pages |
| `tabToDo`, newest 20 | a scan of every site's rows | a backward scan of `(tenant, creation)` |

An existing cell needs two commands with the new code:

1. `upgrade-cell-roles <cell>` for changes 1 and 2. It also updates the tables in each site schema. It took 5.6 s on `cell17`.
2. `migrate-cell <cell>` for change 3. A classic site needs `migrate`, which runs the patch `store_json_fields_as_jsonb`.

The prototype numbers in this document were measured before these changes. The shared-table benchmark has not run on the new frappe-sdmt code yet.

## Pros and cons

### Pros

- A collection costs rows, not tables. The catalog stops growing with collections, and `export-cell-site`, `migrate-cell` and autovacuum stop paying for them.
- No DDL in web requests. Create, field changes and delete become fast row changes (1 ms against 74 to 147 ms), and a failure can no longer leave half a collection behind.
- No per-collection migrate patches. A change to the standard fields is one schema sync of one table.
- `drop_doctype`, its raw `DROP TABLE`, the child DocTypes for multi-references, and the role sync loop all go. So does the name check against standard DocTypes, because entries no longer make DocTypes.
- Draft-reference hiding becomes one query for all reference fields.
- With the frappe-sdmt changes, page reads took 0.07 to 0.2 ms in the prototype, also with 1,000 sites in the table.

### Cons

- It depends on three frappe-sdmt changes. They are made on `cell-shared-table-reads` but are not in `develop`. Change 1 touches the policy of every shared table and still needs a security review. On a cell without the changes, the entry table is slower than one DocType for each collection, because each site's own tables hold only that site's rows.
- The app takes on validation that Frappe does for DocFields: types, required values, references, and HTML sanitizing for rich text. A gap in sanitizing is an XSS risk on public pages.
- The entry list leaves Frappe's `@framework/ui` list view and needs an app read method, `get_entries`. This reverses part of the decision "entries through Frappe's own methods". Writes can stay on `frappe.client`.
- Desk shows `data` as raw JSON. Report Builder, Desk filters and Link search do not see the fields.
- References lose Frappe's link checks. The app checks them on save and must handle deleted targets.
- A filter on a field in `data` cannot use an index, because no `jsonb` operator is leakproof. It reads the published entries of one collection on one site. That is fine up to a few thousand entries, not for very large collections.
- Owned and mapped collections read entries in two different ways (`frappe.qb` against `get_all`), so `query_page_entries` has two paths.
- Existing collections need a backfill patch and a later release to drop the old tables.

### Recommendation

Build this after `cell-shared-table-reads` is reviewed and merged into frappe-sdmt `develop`. Change 1 also fixes the slow reads of every shared table, and it is the larger win. With changes 1 to 3, JSON entries are the better design for a cell. They remove all per-collection DDL and catalog cost and keep page reads under a millisecond. On a classic site the gain is smaller, so the app should build this only if cells are the target. Before the build starts, run `shared_table_benchmark.py` again on the new frappe-sdmt code.
