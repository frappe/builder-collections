from unittest.mock import patch

import frappe

from builder_collections import api
from builder_collections.collections.registry import IMPORT_DOCTYPE
from builder_collections.tests.fixtures import OUTSIDER, CollectionsTestCase
from builder_collections.tests.imports.fake_web import serve
from builder_collections.tests.imports.test_agent import INDEX_WITH_FEED
from builder_collections.tests.imports.test_sources import INDEX, RSS

FEED_URL = "https://blog.example.com/index.xml"


class TestImportApi(CollectionsTestCase):
	"""The methods of the import dialog, as a Collections editor calls them."""

	def setUp(self):
		super().setUp()
		serve(
			self,
			{
				"https://blog.example.com/": (INDEX_WITH_FEED, "text/html"),
				"https://plain.example.com/": (INDEX, "text/html"),
				FEED_URL: (RSS, "application/rss+xml"),
			},
		)

	def test_the_preview_finds_the_feed_that_a_blog_page_lists(self):
		preview = api.preview_import({"type": "feed", "url": "https://blog.example.com/"})

		self.assertEqual(preview["source"], {"type": "feed", "url": FEED_URL})
		self.assertEqual(preview["count"], 2)
		self.assertEqual([record["title"] for record in preview["sample_records"]], ["Hello World", "Second"])
		self.assertEqual(preview["column_values"]["author"], ["Jane Doe"])
		self.assertEqual(len(preview["failures"]), 1)

	def test_a_page_behind_a_bot_check_falls_back_on_the_usual_feed_path(self):
		serve(
			self, {"https://guarded.example.com/": 403, "https://guarded.example.com/feed": (RSS, "text/xml")}
		)

		preview = api.preview_import({"type": "feed", "url": "https://guarded.example.com/"})

		self.assertEqual(preview["source"]["url"], "https://guarded.example.com/feed")
		# the page's 403 was tried and dropped, so it shows to no one
		self.assertEqual(frappe.local.message_log, [])

	def test_an_import_into_a_new_collection_makes_a_field_for_each_column(self):
		with patch("frappe.enqueue_doc"):
			started = api.start_import(
				{"type": "feed", "url": FEED_URL}, label=f"Posts {frappe.generate_hash(6)}"
			)
		self.addCleanup(self.delete_collection, started["collection"])
		self.addCleanup(frappe.delete_doc, IMPORT_DOCTYPE, started["name"], force=True)

		fields = {(field["fieldname"], field["fieldtype"]) for field in api.get_fields(started["collection"])}
		expected = {
			("body", "Text Editor"),
			("cover_image", "Attach Image"),
			("published_on", "Date"),
			("author", "Data"),
		}
		self.assertLessEqual(expected, fields)
		self.assertEqual(frappe.db.get_value(IMPORT_DOCTYPE, started["name"], "status"), "Queued")

	def test_a_user_with_no_access_role_cannot_import(self):
		frappe.set_user(OUTSIDER)
		self.assertFalse(api.get_access()["can_import"])
		with self.assertRaises(frappe.PermissionError):
			api.preview_import({"type": "feed", "url": "https://blog.example.com/"})
