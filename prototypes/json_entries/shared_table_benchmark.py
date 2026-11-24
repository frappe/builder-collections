"""PROTOTYPE, throwaway. A shared entry table for 1,000 sites, under the row-level security of a
frappe-sdmt cell. It makes the scratch database `proto_json_wipe_me` and drops it at the end.

    <bench>/env/bin/python -I <this file> <postgres superuser>

Questions: does Postgres use `tenant` as an index condition, and which index and policy serve
the page reads of a JSON entry table?
"""

import json
import statistics
import sys
import time

import psycopg

DATABASE = "proto_json_wipe_me"
SITES = 1_000
POSTS_PER_SITE = 200
BIG_SITE_POSTS = 20_000
RUNS = 30

# the cell's own policies, copied from `pg_policy` on cell17
CELL_POLICIES = [
	"create policy tenant_isolation on entry using ((tenant)::text = (select current_setting('frappe.tenant')))",
	"create policy site_rows on entry using ((tenant)::text = ((select site_tenant_for_role(current_user)))::text)",
]
POLICIES = {
	"cell (two policies, as today)": CELL_POLICIES,
	"cell tenant_isolation only": CELL_POLICIES[:1],
	"one policy, no cast": ["create policy p on entry using (tenant = current_setting('frappe.tenant'))"],
}
INDEXES = {
	"(collection, published, modified)": "create index list_index on entry (collection, published, modified)",
	"(tenant, collection, published, modified)": "create index list_index on entry (tenant, collection, published, modified)",
}
QUERIES = {
	"slug lookup": "select * from entry where collection = 'Posts' and slug = 'post-123'",
	"published list": "select name, title, slug, modified, data_jsonb from entry where collection = 'Posts' and published = 1 order by modified desc limit 20",
	"filter jsonb key": "select name from entry where collection = 'Posts' and published = 1 and data_jsonb->>'category' = 'c7' order by modified desc limit 20",
	"filter json key": "select name from entry where collection = 'Posts' and published = 1 and data_json->>'category' = 'c7' order by modified desc limit 20",
	"draft references": "select name from entry where name = any(%(names)s) and published = 1",
}

SETUP = """
create table entry (
	tenant varchar(140) not null default current_setting('frappe.tenant'),
	name varchar(140) not null, collection varchar(140), title varchar(140), slug varchar(140),
	published smallint default 0, modified timestamp(6), data_json json, data_jsonb jsonb,
	primary key (tenant, name), unique (tenant, collection, slug));
create function site_tenant_for_role(role name) returns text language sql stable as 'select null::text';
create role proto_site nologin;
grant select on entry to proto_site;
alter table entry enable row level security;
alter table entry force row level security;
insert into entry
select 'site' || site, 'site' || site || '-post-' || post, 'Posts', 'Post ' || post, 'post-' || post,
	(post % 4 <> 0)::int, now() - post * interval '1 second', data::json, data
from generate_series(1, %(sites)s) site,
	lateral generate_series(1, case when site = 1 then %(big)s else %(posts)s end) post,
	lateral (select jsonb_build_object('category', 'c' || (post % 50), 'reading_time', post % 30,
		'tags', jsonb_build_array('site' || site || '-tag-' || (post % 20))) as data) values;
insert into entry
select 'site' || site, 'site' || site || '-tag-' || tag, 'Tags', 'Tag ' || tag, 'tag-' || tag,
	(tag % 2)::int, now(), '{}', '{}'
from generate_series(1, %(sites)s) site, generate_series(0, 19) tag;
analyze entry;
"""


def connect(dbname: str, user: str) -> psycopg.Connection:
	return psycopg.connect(host="localhost", dbname=dbname, user=user, autocommit=True)


def measure(connection, sql: str, params: dict) -> dict:
	plan = "\n".join(row[0] for row in connection.execute(f"explain (analyze, costs off) {sql}", params))
	samples = []
	for _ in range(RUNS):
		start = time.perf_counter()
		connection.execute(sql, params).fetchall()
		samples.append((time.perf_counter() - start) * 1000)
	removed = sum(int(line.split(":")[1]) for line in plan.splitlines() if "Rows Removed by Filter" in line)
	return {
		"ms": round(statistics.median(samples), 3),
		"tenant_in_index_cond": any("Index Cond" in line and "tenant" in line for line in plan.splitlines()),
		"rows_removed_by_filter": removed,
	}


def run_case(connection, policy: list[str], index: str, site: str) -> dict:
	connection.execute("reset role")
	connection.execute("drop policy if exists tenant_isolation on entry; drop policy if exists site_rows on entry; drop policy if exists p on entry")
	connection.execute("drop index if exists list_index")
	for statement in [*policy, index]:
		connection.execute(statement)
	connection.execute("analyze entry")
	connection.execute(f"set frappe.tenant = '{site}'")
	connection.execute("set role proto_site")
	names = [f"{site}-tag-{tag}" for tag in range(20)]
	return {label: measure(connection, sql, {"names": names}) for label, sql in QUERIES.items()}


def main(superuser: str) -> None:
	with connect("postgres", superuser) as admin:
		admin.execute(f"drop database if exists {DATABASE}")
		admin.execute(f"create database {DATABASE}")
	try:
		with connect(DATABASE, superuser) as connection:
			connection.execute(SETUP.replace("%(sites)s", str(SITES)).replace("%(posts)s", str(POSTS_PER_SITE)).replace("%(big)s", str(BIG_SITE_POSTS)))
			results = {"rows": connection.execute("select count(*) from entry").fetchone()[0]}
			for policy_label, policy in POLICIES.items():
				for index_label, index in INDEXES.items():
					for site in ("site500", "site1"):
						key = f"{policy_label} | {index_label} | {site}"
						results[key] = run_case(connection, policy, index, site)
		print(json.dumps(results, indent=1))
	finally:
		with connect("postgres", superuser) as admin:
			admin.execute(f"drop database if exists {DATABASE}")
			admin.execute("drop role if exists proto_site")


if __name__ == "__main__":
	main(sys.argv[1])
