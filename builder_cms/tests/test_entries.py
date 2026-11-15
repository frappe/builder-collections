# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_cms.tests.fixtures import OUTSIDER, CMSTestCase


class TestEntries(CMSTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(
			[{"label": "Body", "fieldtype": "Text Editor"}, {"label": "Views", "fieldtype": "Int"}]
		)
		self.entries = self.collection.entries()
		self.entries.save({"title": "Hello World", "body": "<p>Hi</p>", "views": 5, "published": 1})
		self.entries.save({"title": "Second Post", "views": 50, "published": 1})
		self.entries.save({"title": "Draft Post", "views": 500})

	def test_a_saved_entry_gets_a_slug_from_its_title(self):
		[entry] = self.entries.query(filters={"slug": "hello-world"})

		self.assertEqual((entry["title"], entry["published"]), ("Hello World", 1))
		self.assertEqual(set(entry), {"name", "title", "slug", "published", "modified"})

	def test_a_change_keeps_the_fields_it_does_not_name(self):
		[entry] = self.entries.query(filters={"slug": "hello-world"})

		self.entries.save({"name": entry["name"], "title": "Renamed"})

		saved = self.entries.get(entry["name"])
		self.assertEqual(
			(saved["title"], saved["body"], saved["slug"]), ("Renamed", "<p>Hi</p>", "hello-world")
		)

	def test_query_takes_fields_operators_and_order(self):
		rows = self.entries.query(fields=["views"], filters=[["views", ">", 10]], order_by="views asc")

		self.assertEqual([row["views"] for row in rows], [50, 500])
		self.assertEqual(len(self.entries.query(filters=[["title", "like", "%Post"]])), 2)
		self.assertEqual(len(self.entries.query(filters=[["slug", "in", ["hello-world", "second-post"]]])), 2)

	def test_unknown_fields_operators_and_page_lengths_are_refused(self):
		for query in (
			{"fields": ["owner"]},
			{"filters": [["owner", "=", "Administrator"]]},
			{"filters": [["views", "is", "set"]]},
			{"order_by": "owner desc"},
			{"page_length": 500},
		):
			with self.subTest(query=query), self.assertRaises(frappe.ValidationError):
				self.entries.query(**query)

	def test_a_visitor_sees_published_entries_only(self):
		visitor = self.collection.page_entries()
		[draft] = self.entries.query(filters={"slug": "draft-post"})

		self.assertEqual(len(visitor.query()), 2)
		self.assertEqual(visitor.query(filters={"published": 0}), [])
		with self.assertRaises(frappe.DoesNotExistError):
			visitor.get(draft["name"])
		self.assertEqual(len(self.collection.page_entries(include_drafts=True).query()), 3)

	def test_a_visitor_cannot_write(self):
		with self.assertRaises(frappe.PermissionError):
			self.collection.page_entries().save({"title": "Refused"})

	def test_an_outsider_cannot_read_as_a_user(self):
		frappe.set_user(OUTSIDER)

		with self.assertRaises(frappe.PermissionError):
			self.entries.query()


class TestReferences(CMSTestCase):
	def test_references_save_and_read_entry_names(self):
		tags = self.make_collection()
		news, tech = (tags.entries().save({"title": title})["name"] for title in ("News", "Tech"))
		posts = self.make_collection(
			[
				{"label": "Topic", "fieldtype": "Link", "options": tags.name},
				{"label": "Tags", "fieldtype": "Table MultiSelect", "options": tags.name},
			]
		)

		entry = posts.entries().save({"title": "Hello", "topic": news, "tags": [news, tech]})

		self.assertEqual((entry["topic"], entry["tags"]), (news, [news, tech]))
		self.assertEqual(posts.entries().query(fields=["tags"])[0]["tags"], [news, tech])
		self.assertEqual(
			{field["fieldname"]: field.get("links_to") for field in posts.fields}["tags"], tags.name
		)
