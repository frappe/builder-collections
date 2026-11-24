"""PROTOTYPE, throwaway. Compares today's owned collections (one custom DocType each) with JSON entries
(one entry table) on a frappe-sdmt cell site. It makes and drops its own DocTypes.

Run from the bench's sites folder:
    ../env/bin/python -I <this file> proto-json-wipe-me.localhost
"""

import json
import random
import statistics
import sys
import time
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP_ROOT))

import frappe  # noqa: E402
from frappe.query_builder import Order  # noqa: E402

COLLECTIONS = 10
ENTRIES = 5_000
RUNS = 50
CATEGORIES = [f"c{index}" for index in range(50)]
FIELDS = [
	{"label": "Summary", "fieldtype": "Small Text"},
	{"label": "Body", "fieldtype": "Text Editor"},
	{"label": "Cover", "fieldtype": "Attach Image"},
	{"label": "Category", "fieldtype": "Data", "in_standard_filter": 1},
	{"label": "Reading Time", "fieldtype": "Int"},
	{"label": "Featured", "fieldtype": "Check"},
]
ENTRY_TABLES = {"json": "PROTO Entry Json", "jsonb": "PROTO Entry Jsonb"}


def timed(function, runs=RUNS) -> float:
	"""Median milliseconds of `runs` calls, after one warm-up call."""
	function()
	samples = []
	for _ in range(runs):
		start = time.perf_counter()
		function()
		samples.append((time.perf_counter() - start) * 1000)
	return round(statistics.median(samples), 3)


def once(function) -> float:
	start = time.perf_counter()
	function()
	return round((time.perf_counter() - start) * 1000, 1)


def count_site_relations() -> int:
	schema = frappe.db.sql("select current_setting('search_path')")[0][0].split(",")[-1].strip()
	return frappe.db.sql(
		"select count(*) from pg_class where relnamespace = to_regnamespace(%s)", schema.strip('"')
	)[0][0]


def make_entry_values(index: int, tag_names: list[str]) -> dict:
	return {
		"summary": f"Summary of post {index}",
		"body": f"<p>Body of post {index}</p>" * 5,
		"cover": f"/files/cover-{index}.png",
		"category": random.choice(CATEGORIES),
		"reading_time": random.randint(1, 30),
		"featured": int(index % 7 == 0),
		"tags": random.sample(tag_names, 3),
	}


# ---- today: one custom DocType for each collection ----


def make_owned_collection(label: str, tags_doctype: str | None):
	from builder_collections.collections import schema

	schema.MODULE = "Custom"
	schema.is_collection = lambda name: True
	doctype = f"PROTO Collection {label}"
	fields = list(FIELDS)
	if tags_doctype:
		fields.append({"label": "Tags", "fieldtype": "Table MultiSelect", "options": tags_doctype})
	owned = schema.OwnedSchema(doctype)
	owned.create(fields, ["System Manager"])
	frappe.db.commit()
	return owned


def measure_owned() -> dict:
	before = count_site_relations()
	tags = make_owned_collection("Tags", None)
	create_ms = [once(lambda index=index: make_owned_collection(f"Posts {index}", tags.doctype)) for index in range(COLLECTIONS)]
	after = count_site_relations()
	from builder_collections.collections.schema import OwnedSchema

	posts = OwnedSchema("PROTO Collection Posts 0")
	add_ms = once(lambda: (posts.update_fields([{"label": "Author Note", "fieldtype": "Data"}], [], [], []), frappe.db.commit()))
	remove_ms = once(lambda: (posts.update_fields([], [], ["author_note"], []), frappe.db.commit()))
	tag_names = fill_owned(tags, posts)
	reads = measure_owned_reads(posts, tags, tag_names)
	delete_ms = [once(lambda index=index: (drop_owned(f"PROTO Collection Posts {index}"), frappe.db.commit())) for index in range(COLLECTIONS)]
	drop_owned(tags.doctype)
	frappe.db.commit()
	return {
		"relations_per_collection": (after - before) / (COLLECTIONS + 1),
		"create_collection_ms_median": statistics.median(create_ms),
		"add_field_ms": add_ms,
		"remove_field_ms": remove_ms,
		"delete_collection_ms_median": statistics.median(delete_ms),
		"reads": reads,
	}


def drop_owned(doctype: str) -> None:
	from builder_collections.collections import schema

	# OwnedSchema.delete refuses while Posts links to Tags, so drop the tables directly
	tables =[f.options for f in schema.OwnedSchema(doctype).fields if f.fieldtype == "Table MultiSelect"]
	schema.drop_doctype(doctype)
	for table in tables:
		schema.drop_doctype(table)


def fill_owned(tags, posts) -> list[str]:
	now = frappe.utils.now()
	tag_rows = [(frappe.generate_hash(length=10), f"Tag {i}", f"tag-{i}", int(i % 2 == 0), now, now, "Administrator", "Administrator") for i in range(200)]
	frappe.db.bulk_insert(tags.doctype, ["name", "title", "slug", "published", "creation", "modified", "owner", "modified_by"], tag_rows)
	tag_names = [row[0] for row in tag_rows]
	post_rows, child_rows = [], []
	child_doctype = next(f.options for f in posts.fields if f.fieldtype == "Table MultiSelect")
	for index in range(ENTRIES):
		values = make_entry_values(index, tag_names)
		name = frappe.generate_hash(length=10)
		modified = frappe.utils.add_to_date(now, seconds=-index)
		post_rows.append((name, f"Post {index}", f"post-{index}", int(index % 4 != 0), values["summary"], values["body"], values["cover"], values["category"], values["reading_time"], values["featured"], modified, modified, "Administrator", "Administrator"))
		for idx, tag in enumerate(values["tags"], start=1):
			child_rows.append((frappe.generate_hash(length=10), name, posts.doctype, "tags", idx, tag, modified, modified, "Administrator", "Administrator"))
	frappe.db.bulk_insert(posts.doctype, ["name", "title", "slug", "published", "summary", "body", "cover", "category", "reading_time", "featured", "creation", "modified", "owner", "modified_by"], post_rows)
	frappe.db.bulk_insert(child_doctype, ["name", "parent", "parenttype", "parentfield", "idx", "entry", "creation", "modified", "owner", "modified_by"], child_rows)
	frappe.db.commit()
	return tag_names


def measure_owned_reads(posts, tags, tag_names) -> dict:
	from builder_collections.collections.query import to_frappe_query

	fieldnames = [f.fieldname for f in posts.fields]

	def read(filters=None, page_length=20):
		return frappe.get_all(posts.doctype, **to_frappe_query(posts, fieldnames, filters, page_length=page_length))

	def hide_drafts():
		entries = read()
		names = {tag for entry in entries for tag in [row["entry"] for row in entry.tags]}
		return frappe.get_all(tags.doctype, filters={"name": ["in", list(names)], "published": 1}, pluck="name")

	return {
		"slug_lookup_ms": timed(lambda: read({"slug": "post-1234"}, 1)),
		"published_list_ms": timed(lambda: read()),
		"filter_on_field_ms": timed(lambda: read({"category": "c7"})),
		"list_and_draft_tags_ms": timed(hide_drafts),
	}


# ---- JSON entries: one entry table ----


def make_entry_table(doctype: str, column_type: str) -> None:
	fields = [
		{"fieldname": "collection", "fieldtype": "Data", "reqd": 1},
		{"fieldname": "title", "fieldtype": "Data", "reqd": 1},
		{"fieldname": "slug", "fieldtype": "Data", "reqd": 1},
		{"fieldname": "published", "fieldtype": "Check"},
		{"fieldname": "data", "fieldtype": "JSON"},
	]
	frappe.get_doc({"doctype": "DocType", "name": doctype, "module": "Custom", "custom": 1, "autoname": "hash", "fields": fields, "permissions": [{"role": "System Manager", "read": 1}]}).insert()
	frappe.db.commit()
	if column_type == "jsonb":
		frappe.db.sql_ddl(f'alter table "tab{doctype}" alter column data type jsonb using data::jsonb')
	frappe.db.add_unique(doctype, ["collection", "slug"])
	frappe.db.add_index(doctype, ["collection", "published", "modified"])
	frappe.db.commit()


def make_json_collection(collections_doctype: str, label: str) -> None:
	frappe.get_doc({"doctype": collections_doctype, "label": label, "fields": json.dumps(FIELDS)}).insert()
	frappe.db.commit()


def fill_entry_table(doctype: str) -> list[str]:
	now = frappe.utils.now()
	columns = ["name", "collection", "title", "slug", "published", "data", "creation", "modified", "owner", "modified_by"]
	tag_rows = [(frappe.generate_hash(length=10), "Tags", f"Tag {i}", f"tag-{i}", int(i % 2 == 0), "{}", now, now, "Administrator", "Administrator") for i in range(200)]
	frappe.db.bulk_insert(doctype, columns, tag_rows)
	tag_names = [row[0] for row in tag_rows]
	random.seed(7)
	for collection in range(COLLECTIONS):
		rows = []
		for index in range(ENTRIES):
			modified = frappe.utils.add_to_date(now, seconds=-index)
			values = json.dumps(make_entry_values(index, tag_names))
			rows.append((frappe.generate_hash(length=10), f"Posts {collection}", f"Post {index}", f"post-{index}", int(index % 4 != 0), values, modified, modified, "Administrator", "Administrator"))
		frappe.db.bulk_insert(doctype, columns, rows)
	frappe.db.commit()
	return tag_names


def query_json(doctype: str, filters: dict | None = None, page_length: int = 20) -> list[dict]:
	entry = frappe.qb.DocType(doctype)
	query = (
		frappe.qb.from_(entry)
		.select(entry.name, entry.title, entry.slug, entry.published, entry.modified, entry.data)
		.where(entry.collection == "Posts 0")
		.where(entry.published == 1)
		.orderby(entry.modified, order=Order.desc)
		.limit(page_length)
	)
	for key, value in (filters or {}).items():
		column = entry[key] if key in ("slug", "title") else entry.data.get_text_value(key)
		query = query.where(column == value)
	rows = query.run(as_dict=True)
	for row in rows:
		row.update(frappe.parse_json(row.pop("data")))
	return rows


def measure_json(doctype: str, column_type: str, collections_doctype: str) -> dict:
	before = count_site_relations()
	install_ms = once(lambda: make_entry_table(doctype, column_type))
	after_install = count_site_relations()
	create_ms = [once(lambda index=index: make_json_collection(collections_doctype, f"{column_type} Posts {index}")) for index in range(COLLECTIONS)]
	after = count_site_relations()
	tag_names = fill_entry_table(doctype)

	def hide_drafts():
		entries = query_json(doctype)
		names = list({tag for entry in entries for tag in entry["tags"]})
		return frappe.get_all(doctype, filters={"name": ["in", names], "published": 1}, pluck="name")

	def remove_field():
		if column_type == "jsonb":
			frappe.db.sql(f'update "tab{doctype}" set data = data - \'featured\' where collection = %s', "Posts 9")
		else:
			for name, data in frappe.get_all(doctype, filters={"collection": "Posts 9"}, fields=["name", "data"], as_list=True):
				values = frappe.parse_json(data)
				values.pop("featured", None)
				frappe.db.set_value(doctype, name, "data", json.dumps(values), update_modified=False)
		frappe.db.commit()

	reads = {
		"slug_lookup_ms": timed(lambda: query_json(doctype, {"slug": "post-1234"}, 1)),
		"published_list_ms": timed(lambda: query_json(doctype)),
		"filter_on_field_ms": timed(lambda: query_json(doctype, {"category": "c7"})),
		"list_and_draft_tags_ms": timed(hide_drafts),
	}
	return {
		"install_once_ms": install_ms,
		"relations_for_the_entry_table": after_install - before,
		"relations_per_collection": (after - after_install) / COLLECTIONS,
		"create_collection_ms_median": statistics.median(create_ms),
		"remove_field_from_5000_entries_ms": once(remove_field),
		"rows_in_table": frappe.db.count(doctype),
		"reads": reads,
		"plan_filter_on_field": explain(doctype, "c7"),
	}


def explain(doctype: str, category: str) -> list[str]:
	rows = frappe.db.sql(
		f"""explain (analyze, buffers, costs off) select name from "tab{doctype}"
		where collection = 'Posts 0' and published = 1 and data->>'category' = %s
		order by modified desc limit 20""",
		category,
	)
	return [row[0] for row in rows]


def make_collections_doctype(doctype: str) -> None:
	fields = [{"fieldname": "label", "fieldtype": "Data"}, {"fieldname": "fields", "fieldtype": "JSON"}]
	frappe.get_doc({"doctype": "DocType", "name": doctype, "module": "Custom", "custom": 1, "autoname": "hash", "fields": fields, "permissions": [{"role": "System Manager", "read": 1}]}).insert()
	frappe.db.commit()


def main(site: str) -> None:
	frappe.init(site=site, sites_path=".")
	frappe.connect()
	frappe.set_user("Administrator")
	random.seed(7)
	results = {"collections": COLLECTIONS, "entries_per_collection": ENTRIES, "runs": RUNS}
	results["owned_doctypes"] = measure_owned()
	make_collections_doctype("PROTO Collection Row")
	for column_type, doctype in ENTRY_TABLES.items():
		results[f"json_entries_{column_type}"] = measure_json(doctype, column_type, "PROTO Collection Row")
	print(json.dumps(results, indent=1, default=str))
	frappe.destroy()


if __name__ == "__main__":
	main(sys.argv[1])
