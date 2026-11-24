"""PROTOTYPE, throwaway. Copies a cell's site role, group, tenant function and `site_rows` policy into the
scratch database `proto_rls_wipe_me`, then changes one part at a time to find what keeps `tenant`
out of the index condition. Drops the database and roles at the end.

    <bench>/env/bin/python -I <this file> <postgres superuser>
"""

import sys

import psycopg

DATABASE = "proto_rls_wipe_me"
SITES = 1_000
ROLES = ("proto_owner", "proto_sites", "proto_site_500")

SETUP = """
create role proto_owner nologin;
create role proto_sites nologin;
create role proto_site_500 nologin noinherit;
grant proto_sites to proto_site_500 with inherit true, set false;
create schema frappe_cell;
create table frappe_cell.site_roles (role_name name primary key, tenant varchar(140));
insert into frappe_cell.site_roles values ('proto_site_500', 'site500');
create table entry (tenant varchar(140) not null, name varchar(140) not null, primary key (tenant, name));
insert into entry select 'site' || s, 'Administrator' from generate_series(1, 1000) s;
insert into entry select 'site' || s, 'user' || u from generate_series(1, 1000) s, generate_series(1, 50) u;
grant usage on schema frappe_cell to proto_sites;
-- only the variant without security definer needs this
grant select on frappe_cell.site_roles to proto_sites;
grant select on entry to proto_sites;
alter table entry enable row level security;
alter table entry force row level security;
analyze entry;
"""
CELL_FUNCTION = """drop function if exists frappe_cell.site_tenant_for_role(name) cascade;
create function frappe_cell.site_tenant_for_role(role name) returns {returns}
	language sql stable {security} {search_path}
	as $$ select tenant from frappe_cell.site_roles where role_name = role $$"""
CELL = {"returns": "varchar", "security": "security definer", "search_path": "set search_path to 'pg_catalog'"}
CELL_POLICY = "(tenant)::text = ((select frappe_cell.site_tenant_for_role(current_user)))::text"
VARIANTS = {
	"cell as today": (CELL_FUNCTION.format(**CELL), CELL_POLICY),
	"no security definer": (CELL_FUNCTION.format(**{**CELL, "security": ""}), CELL_POLICY),
	"no set search_path": (CELL_FUNCTION.format(**{**CELL, "search_path": ""}), CELL_POLICY),
	"returns text": (CELL_FUNCTION.format(**{**CELL, "returns": "text"}), CELL_POLICY),
	"cast inside the subquery": (
		CELL_FUNCTION.format(**CELL),
		"(tenant)::text = (select frappe_cell.site_tenant_for_role(current_user)::text)",
	),
	"function, fixed argument": (
		CELL_FUNCTION.format(**CELL),
		"(tenant)::text = ((select frappe_cell.site_tenant_for_role('proto_site_500')))::text",
	),
	"current_user, no function": (CELL_FUNCTION.format(**CELL), "(tenant)::text = (select current_user::text)"),
	"cell policy, collate default": (
		CELL_FUNCTION.format(**CELL),
		CELL_POLICY + ' collate "default"',
	),
	"setting, not function": (CELL_FUNCTION.format(**CELL), "(tenant)::text = (select current_setting('frappe.tenant'))"),
}
QUERY = "select name from entry where name = 'Administrator'"


def connect(dbname: str, superuser: str) -> psycopg.Connection:
	return psycopg.connect(host="localhost", dbname=dbname, user=superuser, autocommit=True)


def explain(connection, function: str, policy: str) -> list[str]:
	connection.execute("reset role")
	connection.execute(function)
	connection.execute("drop policy if exists site_rows on entry")
	connection.execute(f"create policy site_rows on entry to proto_sites using ({policy})")
	connection.execute("set frappe.tenant = 'site500'")
	connection.execute("set role proto_site_500")
	plan = [row[0] for row in connection.execute(f"explain (analyze, costs off) {QUERY}")]
	# with sequential scans off, an index condition shows whether the planner can use the index at all
	connection.execute("set enable_seqscan = off")
	forced = [row[0] for row in connection.execute(f"explain (analyze, costs off) {QUERY}")]
	connection.execute("reset enable_seqscan")
	keep = lambda lines: [line for line in lines if "Cond" in line or "Filter" in line or "Scan" in line]
	return [*keep(plan), "-- with enable_seqscan off:", *keep(forced)]


def main(superuser: str) -> None:
	with connect("postgres", superuser) as admin:
		admin.execute(f"drop database if exists {DATABASE}")
		admin.execute(f"create database {DATABASE}")
	try:
		with connect(DATABASE, superuser) as connection:
			connection.execute(SETUP)
			connection.execute(CELL_FUNCTION.format(**CELL))
			print("collations:", connection.execute(
				"select pg_collation_for(frappe_cell.site_tenant_for_role('x')),"
				" pg_collation_for(current_user::text), pg_collation_for(current_setting('search_path')),"
				" (select datcollate from pg_database where datname = current_database())"
			).fetchone())
			for label, (function, policy) in VARIANTS.items():
				print(f"== {label}")
				for line in explain(connection, function, policy):
					print("  ", line.strip())
	finally:
		with connect("postgres", superuser) as admin:
			admin.execute(f"drop database if exists {DATABASE}")
			for role in ROLES:
				admin.execute(f"drop role if exists {role}")


if __name__ == "__main__":
	main(sys.argv[1])
