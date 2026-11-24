# PROTOTYPE: JSON entries in a frappe-sdmt cell

Throwaway code. It tests the proposal in [`docs/json-entries.md`](../../docs/json-entries.md). Do not import it from the app.

Run on 2026-11-19, on the `sdmt` bench (frappe-sdmt `develop`, Postgres 17.11). Findings 1 to 3 are fixed on the frappe-sdmt branch `cell-shared-table-reads`. See [The frappe-sdmt changes](../../docs/json-entries.md#the-frappe-sdmt-changes). These results are from before the fixes.

## Scripts

| Script | Tests | Makes and drops |
| --- | --- | --- |
| `site_benchmark.py` | Today's owned collections (the real `OwnedSchema` and `to_frappe_query`) against one entry table, with `json` and `jsonb` | Its DocTypes, on a scratch cell site |
| `shared_table_benchmark.py` | One shared entry table for 1,000 sites, under the cell's row-level security, with three policy forms and two indexes | The database `proto_json_wipe_me` and the role `proto_site` |
| `policy_bisect.py` | Why `site_rows` keeps `tenant` out of the index condition. It copies the cell's roles, tenant function and policy, then changes one part at a time | The database `proto_rls_wipe_me` and three `proto_` roles |

### Run `site_benchmark.py`

Run these commands from the bench's `sites` folder. `PY` is `<bench>/env/bin/python`.

1. Make a scratch cell:
   `$PY -m frappe.utils.bench_helper frappe new-cell protojson --db-name sdmt_protojson --db-password <random> --db-host localhost --db-port 5432 --db-root-username <superuser> --db-root-password unused`
2. Make a scratch site:
   `$PY -m frappe.utils.bench_helper frappe new-site proto-json-wipe-me.localhost --cell protojson --admin-password admin --db-root-username <superuser> --db-root-password unused`
3. Run the script:
   `$PY -I <this folder>/site_benchmark.py proto-json-wipe-me.localhost`
4. Drop the site. This also drops its schema and role:
   `$PY -m frappe.utils.bench_helper frappe drop-site proto-json-wipe-me.localhost --db-root-username <superuser> --db-root-password unused --no-backup --force`
5. Drop the cell:
   `$PY -m frappe.utils.bench_helper frappe drop-cell protojson --db-root-username <superuser> --db-root-password unused`
6. Delete `<bench>/archived/sites/proto-json-wipe-me.localhost`.

### Run `shared_table_benchmark.py`

`$PY -I shared_table_benchmark.py <superuser>`. It drops its database and role when it ends.

## Results

The raw output is in `results/`. Times are medians, in milliseconds.

### Cost of a collection (`site_benchmark.py`, one site)

| | One DocType for each collection | One entry table |
| --- | --- | --- |
| Postgres relations for each collection | 6.7 | 0 (5 once, for the table) |
| Create a collection | 147 | 1 |
| Add a field | 140 | a row change |
| Remove a field | 115 | `jsonb`: 60 for 5,000 entries. `json`: 8,942 (each entry saved) |
| Delete a collection | 74 | one `DELETE` |

### Page reads on one site (`site_benchmark.py`, 5,000 posts, 10 collections in the entry table)

| Read | One DocType | Entry table, `json` | Entry table, `jsonb` |
| --- | --- | --- | --- |
| Slug lookup | 0.99 | 0.25 | 0.25 |
| Published list, 20 | 1.45 | 0.18 | 0.19 |
| Filter on a field | 1.15 | 0.62 | 0.29 |
| List and draft tags | 1.87 | 5.68 | 5.68 |

The DocType column includes `to_frappe_query` and the child table query for tags. The draft check is slow in the entry table for the reason in the next section.

### Shared table for 1,000 sites (`shared_table_benchmark.py`, 239,800 rows)

`site500` has 200 posts. `site1` has 20,000.

| Policy | Index for lists | Slug lookup | Published list | Filter, `jsonb` | Draft references |
| --- | --- | --- | --- | --- | --- |
| The cell's two policies | either | 7.8 to 13 | 2.1 to 19 | 15 to 23 | 137 to 205 |
| One policy | `(collection, published, modified)` | 0.07 | 0.15 (`site1`: 2.6 to 4.2) | 0.10 (`site1`: 1.7 to 46) | 0.13 |
| One policy | `(tenant, collection, published, modified)` | 0.07 | 0.10 | 0.10 to 0.18 | 0.12 |

## What the prototype found

1. **The `site_rows` policy stops Postgres from using `tenant` in an index.** Site roles read through `site_rows`: `tenant = (select frappe_cell.site_tenant_for_role(current_user))`. The function's argument has type `name`, so its result has collation `C`. The `tenant` column and its indexes use the database default (`en_US.UTF-8` on this bench), and an index cannot serve a comparison in another collation. So every query scans the matching rows of all sites. `policy_bisect.py` copies the cell's roles, function and policy, and changes one part at a time. Only a collation change helps: with `collate "default"` added to the policy, `tenant` is an index condition. In `shared_table_benchmark.py`, reads with a default-collation policy are 20 to 1,700 times faster. On cell17, `frappe_cell.site_tenant_for_role('x')` also returns collation `C`. A `tabUser` lookup of `Administrator` reads 997 index entries to return 1 row, and a `Has Role` read for `Administrator` reads 28,913 rows to return 29. This is a frappe-sdmt issue for every shared table, not only for collections.

   The case labeled "cell (two policies, as today)" in `shared_table_benchmark.py` gives both policies to one role, which a real cell does not do. Its slow numbers come from the `C` collation of `site_rows`, not from the second policy.
2. **A list index must start with `tenant`.** frappe-sdmt adds `tenant` to unique indexes only. With one policy and `(collection, published, modified)`, the planner still scans other sites' rows for the large site (46 ms). `(tenant, collection, published, modified)` keeps every read under 0.2 ms.
3. **`jsonb`, not `json`.** `jsonb` filters are up to 5 times faster. Removing a field is one `UPDATE` (60 ms) instead of 5,000 saves (8.9 s). But Frappe declares a JSON field as `json`, and one DocType save turned the `jsonb` column back into `json`.
4. **A collection costs no catalog rows and no DDL.** Create, field changes and delete become row changes.
5. **Today's design is protected from finding 1.** Each site's collection tables hold only that site's rows, so the policy problem costs little there. The entry table puts all sites' rows in one table, so it needs fixes 1 to 3 in frappe-sdmt first.
