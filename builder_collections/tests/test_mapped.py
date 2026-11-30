# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_collections import entries_api
from builder_collections.builder_collections.doctype.builder_mapped_collection.builder_mapped_collection import (
	BuilderMappedCollection,
)
from builder_collections.collections.page_entries import query_page_entries
from builder_collections.collections.registry import get_collection
from builder_collections.collections.schema import PUBLISHED_CUSTOM_FIELD
from builder_collections.tests.fixtures import EDITOR, CollectionsTestCase, make_entry


class TestMappedCollection(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.collection = BuilderMappedCollection.map(
			"ToDo", ["description", "priority"], slug_field="name", label="Tasks"
		)
		self.addCleanup(self.delete_collection, self.collection.name)
		self.live = frappe.get_doc(
			{"doctype": "ToDo", "description": "Live", PUBLISHED_CUSTOM_FIELD: 1}
		).insert()
		self.hidden = frappe.get_doc({"doctype": "ToDo", "description": "Hidden"}).insert()

	def test_mapping_adds_a_published_field_and_a_template_page(self):
		self.assertEqual((self.collection.name, self.collection.is_mapped), ("ToDo", True))
		self.assertEqual(self.collection.published_field, PUBLISHED_CUSTOM_FIELD)
		self.assertTrue(frappe.db.exists("Builder Page", self.collection.template_page))
		self.assertCountEqual(
			[field["fieldname"] for field in self.collection.fields], ["description", "priority"]
		)

	def test_pages_see_published_records_and_mapped_fields_only(self):
		[entry] = query_page_entries(
			self.collection.schema, fields=["description"], filters={"slug": self.live.name}
		)
		self.assertEqual((entry["description"], entry["published"]), ("Live", 1))
		self.assertEqual((entry["name"], entry["slug"]), (self.live.name, self.live.name))
		self.assertNotIn("status", entry)
		self.assertNotIn(PUBLISHED_CUSTOM_FIELD, entry)
		self.assertEqual(query_page_entries(self.collection.schema, filters={"slug": self.hidden.name}), [])
		with self.assertRaises(frappe.ValidationError):
			query_page_entries(self.collection.schema, fields=["status"])

	def test_a_page_reads_a_reference_to_a_mapped_collection_as_its_title(self):
		posts = self.make_collection([{"label": "Task", "fieldtype": "Link", "options": "ToDo"}])
		for slug, task in (("live", self.live), ("hidden", self.hidden)):
			make_entry(posts.name, title=slug, slug=slug, published=1, task=task.name)

		entries = query_page_entries(posts.schema, fields=["task"])

		self.assertEqual({row["slug"]: row["task"] for row in entries}, {"live": "Live", "hidden": None})

	def test_the_entries_list_reads_the_doctype_through_frappe(self):
		rows = entries_api.get_entries(
			"ToDo", fields=["name", "description"], filters={"name": self.live.name}
		)

		self.assertEqual(rows, [{"name": self.live.name, "description": "Live"}])
		self.assertEqual(entries_api.get_entry_count("ToDo", {"name": self.live.name}), 1)
		with self.assertRaises(frappe.ValidationError):
			entries_api.get_entry_meta("ToDo")

	def test_fields_change_in_desk_only(self):
		with self.assertRaises(frappe.ValidationError):
			self.collection.update_fields(add=[{"label": "Extra", "fieldtype": "Data"}])

	def test_deleting_keeps_the_records_and_removes_the_published_field(self):
		self.delete_collection(self.collection.name)

		self.assertTrue(frappe.db.exists("ToDo", self.live.name))
		self.assertFalse(
			frappe.db.exists("Custom Field", {"dt": "ToDo", "fieldname": PUBLISHED_CUSTOM_FIELD})
		)


class TestMappingRules(CollectionsTestCase):
	def test_a_slug_field_that_is_not_unique_is_refused(self):
		frappe.set_user("Administrator")

		with self.assertRaises(frappe.ValidationError):
			BuilderMappedCollection.map("ToDo", ["description"], slug_field="status")

	def test_a_access_role_reads_mapped_collections_but_only_a_manager_maps(self):
		frappe.set_user("Administrator")
		collection = BuilderMappedCollection.map("ToDo", ["description"], slug_field="name")
		self.addCleanup(self.delete_collection, collection.name)
		frappe.set_user(EDITOR)

		self.assertEqual(get_collection("ToDo").label, "ToDo")
		with self.assertRaises(frappe.PermissionError):
			BuilderMappedCollection.map("Note", ["title"], slug_field="name")

	def test_a_doctype_maps_once(self):
		frappe.set_user("Administrator")
		collection = BuilderMappedCollection.map("ToDo", ["description"], slug_field="name")
		self.addCleanup(self.delete_collection, collection.name)

		with self.assertRaises((frappe.ValidationError, frappe.DuplicateEntryError)):
			BuilderMappedCollection.map("ToDo", ["description"], slug_field="name")
