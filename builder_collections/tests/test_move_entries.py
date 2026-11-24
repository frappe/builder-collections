# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""A collection made before `Builder Collection Entry` had a DocType of its own. Making one runs DDL,
which commits, so each test drops what it made."""

import frappe
from frappe.tests import IntegrationTestCase

from builder_collections.collections.registry import COLLECTION_DOCTYPE, ENTRY_DOCTYPE
from builder_collections.patches import move_entries_to_entry_table

MODULE = "Builder Collections"


class TestMoveEntries(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.name = f"Collection Legacy {frappe.generate_hash(length=6)}"
		self.tags_table = f"{self.name} Tags"
		self.addCleanup(self.drop)
		self.make_doctype(
			self.name,
			[
				{"fieldname": "title", "label": "Title", "fieldtype": "Data"},
				{"fieldname": "slug", "label": "Slug", "fieldtype": "Data", "unique": 1},
				{"fieldname": "published", "label": "Published", "fieldtype": "Check"},
				{"fieldname": "views", "label": "Views", "fieldtype": "Int", "in_standard_filter": 1},
				self.link("topic", "Topic"),
			],
		)
		# the child table links to the collection's DocType, so it comes second
		self.make_doctype(self.tags_table, [self.link("entry", "Entry")], istable=1)
		doctype = frappe.get_doc("DocType", self.name)
		tags = {
			"fieldname": "tags",
			"label": "Tags",
			"fieldtype": "Table MultiSelect",
			"options": self.tags_table,
		}
		doctype.append("fields", tags)
		doctype.save()
		frappe.get_doc(
			{"doctype": COLLECTION_DOCTYPE, "name": self.name, "label": self.name, "url": "/legacy"}
		).db_insert()
		self.first = frappe.get_doc(
			{"doctype": self.name, "title": "First", "slug": "first", "published": 1, "views": 5}
		)
		self.first.insert()
		self.second = frappe.get_doc(
			{"doctype": self.name, "title": "Second", "slug": "second", "topic": self.first.name}
		)
		self.second.append("tags", {"entry": self.first.name})
		self.second.insert()

	def link(self, fieldname: str, label: str) -> dict:
		return {"fieldname": fieldname, "label": label, "fieldtype": "Link", "options": self.name}

	def make_doctype(self, name: str, fields: list[dict], istable: int = 0) -> None:
		doctype = {"doctype": "DocType", "name": name, "module": MODULE, "custom": 1, "istable": istable}
		permissions = [] if istable else [{"role": "System Manager", "read": 1, "write": 1, "create": 1}]
		frappe.get_doc({**doctype, "autoname": "hash", "fields": fields, "permissions": permissions}).insert()

	def drop(self) -> None:
		frappe.set_user("Administrator")
		frappe.db.delete(ENTRY_DOCTYPE, {"collection": self.name})
		frappe.db.delete(COLLECTION_DOCTYPE, {"name": self.name})
		frappe.db.delete("Builder Collection Field", {"parent": self.name})
		for doctype in (self.name, self.tags_table):
			frappe.delete_doc("DocType", doctype, force=True, ignore_missing=True)
			frappe.db.sql_ddl(f"DROP TABLE IF EXISTS `tab{doctype}`")
		frappe.db.commit()

	def test_fields_and_records_move_with_their_names(self):
		move_entries_to_entry_table.execute()
		move_entries_to_entry_table.execute()

		collection = frappe.get_doc(COLLECTION_DOCTYPE, self.name)
		rows = [
			(row.fieldname, row.fieldtype, row.options, row.in_standard_filter)
			for row in collection.entry_fields
		]
		self.assertEqual(
			rows,
			[
				("views", "Int", None, 1),
				("topic", "Link", self.name, 0),
				("tags", "Table MultiSelect", self.name, 0),
			],
		)
		entries = frappe.get_all(
			ENTRY_DOCTYPE,
			filters={"collection": self.name},
			fields=["name", "title", "published", "data", "creation"],
			order_by="creation asc",
		)
		self.assertEqual([entry.name for entry in entries], [self.first.name, self.second.name])
		self.assertEqual(str(entries[0].creation), str(self.first.creation))
		self.assertEqual(
			[frappe.parse_json(entry.data) for entry in entries],
			[{"views": 5}, {"views": 0, "topic": self.first.name, "tags": [self.first.name]}],
		)
