# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_collections.collections.entry_preview import get_preview_entry
from builder_collections.collections.page_entries import query_page_entries
from builder_collections.collections.query import to_frappe_query
from builder_collections.collections.references import get_links_to
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry


class TestPageEntries(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(
			[{"label": "Body", "fieldtype": "Text Editor"}, {"label": "Views", "fieldtype": "Int"}]
		)
		name = self.collection.name
		make_entry(name, title="Hello World", slug="hello-world", body="<p>Hi</p>", views=5, published=1)
		make_entry(name, title="Second Post", slug="second-post", views=50, published=1)
		make_entry(name, title="Draft Post", slug="draft-post", views=500)

	def query(self, **kwargs) -> list[dict]:
		return query_page_entries(self.collection.schema, include_drafts=True, **kwargs)

	def test_a_page_query_becomes_a_frappe_query(self):
		frappe_query = to_frappe_query(
			self.collection.schema, fields=["views"], filters={"slug": "hello-world"}, order_by="views desc"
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
		[entry] = self.query(filters={"slug": "hello-world"})

		self.assertEqual((entry["title"], entry["published"]), ("Hello World", 1))
		self.assertEqual(set(entry), {"name", "title", "slug", "published", "modified"})

	def test_query_takes_fields_operators_and_order(self):
		rows = self.query(fields=["views"], filters=[["views", ">", 10]], order_by="views asc")

		self.assertEqual([row["views"] for row in rows], [50, 500])
		self.assertEqual(len(self.query(filters=[["title", "like", "%Post"]])), 2)
		self.assertEqual(len(self.query(filters=[["slug", "in", ["hello-world", "second-post"]]])), 2)

	def test_unknown_fields_operators_and_page_lengths_are_refused(self):
		for query in (
			{"fields": ["owner"]},
			{"filters": [["owner", "=", "Administrator"]]},
			{"filters": [["views", "is", "set"]]},
			{"filters": [["views", ">", 1, 2]]},
			{"order_by": "owner desc"},
			{"order_by": "views sideways"},
			{"page_length": 500},
		):
			with self.subTest(query=query), self.assertRaises(frappe.ValidationError):
				self.query(**query)

	def test_a_page_sees_published_entries_unless_drafts_are_asked_for(self):
		self.assertEqual(len(query_page_entries(self.collection.schema)), 2)
		self.assertEqual(query_page_entries(self.collection.schema, filters={"published": 0}), [])
		self.assertEqual(len(self.query()), 3)

	def test_an_entry_needs_a_slug(self):
		with self.assertRaises(frappe.MandatoryError):
			make_entry(self.collection.name, title="No Slug")


class TestReferences(CollectionsTestCase):
	def test_a_page_reads_references_as_titles(self):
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

		[entry] = query_page_entries(posts.schema, include_drafts=True, fields=["topic", "tags"])

		self.assertEqual((entry["topic"], entry["tags"]), ("News", ["News", "Tech"]))
		preview = get_preview_entry(posts, {"title": "Not saved yet", "topic": tech, "tags": [tech, news]})
		self.assertEqual((preview["topic"], preview["tags"]), ("Tech", ["Tech", "News"]))
		links_to = {field["fieldname"]: field.get("links_to") for field in posts.fields}
		self.assertEqual((links_to["topic"], links_to["tags"]), (tags.name, tags.name))

	def test_a_reference_outside_the_collections_links_to_nothing(self):
		for doctype, fieldname in (("ToDo", "allocated_to"), ("User Invitation", "roles")):
			with self.subTest(fieldname=fieldname):
				self.assertIsNone(get_links_to(frappe.get_meta(doctype).get_field(fieldname)))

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

		[page] = query_page_entries(posts.schema, fields=["topic", "tags"])
		[editor] = query_page_entries(posts.schema, include_drafts=True, fields=["topic", "tags"])

		self.assertEqual((page["topic"], page["tags"]), (None, ["News"]))
		self.assertEqual((editor["topic"], editor["tags"]), ("Secret", ["News", "Secret"]))
