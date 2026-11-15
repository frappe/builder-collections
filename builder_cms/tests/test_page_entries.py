# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_cms.collections.query import EntryQuery
from builder_cms.tests.fixtures import CMSTestCase, make_entry


class TestPageEntries(CMSTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(
			[{"label": "Body", "fieldtype": "Text Editor"}, {"label": "Views", "fieldtype": "Int"}]
		)
		name = self.collection.name
		make_entry(name, title="Hello World", slug="hello-world", body="<p>Hi</p>", views=5, published=1)
		make_entry(name, title="Second Post", slug="second-post", views=50, published=1)
		make_entry(name, title="Draft Post", slug="draft-post", views=500)
		self.entries = self.collection.page_entries(include_drafts=True)

	def test_a_page_query_becomes_a_frappe_query(self):
		frappe_query = EntryQuery(self.collection.schema).to_frappe_query(
			fields=["views"], filters={"slug": "hello-world"}, order_by="views desc"
		)

		self.assertEqual(
			frappe_query,
			{
				"fields": ["name", "modified", "title", "slug", "published", "views"],
				"filters": [["slug", "=", "hello-world"], ["published", "=", 1]],
				"order_by": "views desc",
				"start": 0,
				"page_length": 20,
			},
		)

	def test_an_entry_has_the_standard_keys(self):
		[entry] = self.entries.query(filters={"slug": "hello-world"})

		self.assertEqual((entry["title"], entry["published"]), ("Hello World", 1))
		self.assertEqual(set(entry), {"name", "title", "slug", "published", "modified"})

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

	def test_a_page_sees_published_entries_unless_drafts_are_asked_for(self):
		page = self.collection.page_entries()

		self.assertEqual(len(page.query()), 2)
		self.assertEqual(page.query(filters={"published": 0}), [])
		self.assertEqual(len(self.entries.query()), 3)

	def test_an_entry_needs_a_slug(self):
		with self.assertRaises(frappe.MandatoryError):
			make_entry(self.collection.name, title="No Slug")


class TestReferences(CMSTestCase):
	def test_a_page_reads_references_as_entry_names(self):
		tags = self.make_collection()
		news, tech = (make_entry(tags.name, title=title, slug=title.lower()) for title in ("News", "Tech"))
		posts = self.make_collection(
			[
				{"label": "Topic", "fieldtype": "Link", "options": tags.name},
				{"label": "Tags", "fieldtype": "Table MultiSelect", "options": tags.name},
			]
		)
		make_entry(
			posts.name, title="Hello", slug="hello", topic=news, tags=[{"entry": news}, {"entry": tech}]
		)

		[entry] = posts.page_entries(include_drafts=True).query(fields=["topic", "tags"])

		self.assertEqual((entry["topic"], entry["tags"]), (news, [news, tech]))
		self.assertEqual(
			{field["fieldname"]: field.get("links_to") for field in posts.fields}["tags"], tags.name
		)

	def test_a_page_never_sees_a_draft_reference(self):
		tags = self.make_collection()
		live = make_entry(tags.name, title="News", slug="news", published=1)
		draft = make_entry(tags.name, title="Secret", slug="secret")
		posts = self.make_collection(
			[
				{"label": "Topic", "fieldtype": "Link", "options": tags.name},
				{"label": "Tags", "fieldtype": "Table MultiSelect", "options": tags.name},
			]
		)
		tag_rows = [{"entry": live}, {"entry": draft}]
		make_entry(posts.name, title="Hello", slug="hello", published=1, topic=draft, tags=tag_rows)

		[page] = posts.page_entries().query(fields=["topic", "tags"])
		[editor] = posts.page_entries(include_drafts=True).query(fields=["topic", "tags"])

		self.assertEqual((page["topic"], page["tags"]), (None, [live]))
		self.assertEqual((editor["topic"], editor["tags"]), (draft, [live, draft]))
