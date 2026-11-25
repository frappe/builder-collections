"""Bob's handlers, called as the agent loop calls them. Builder's Tool list needs the agent hooks branch,
so these tests leave agent/tools.py alone."""

import json
from unittest.mock import patch

import frappe

from builder_collections.agent import actions, import_tools
from builder_collections.tests.fixtures import OUTSIDER, CollectionsTestCase
from builder_collections.tests.imports.fake_web import serve
from builder_collections.tests.imports.test_importer import BLOG_FIELDS
from builder_collections.tests.imports.test_sources import INDEX, INDEX_2, RECIPE, post_page

INDEX_WITH_FEED = INDEX.replace(
	"<html>", '<html><head><link rel="alternate" type="application/rss+xml" href="/index.xml"></head>'
)


class TestImportTools(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(BLOG_FIELDS)
		serve(
			self,
			{
				"https://blog.example.com/": (INDEX_WITH_FEED, "text/html"),
				"https://blog.example.com/p/one": (post_page("One"), "text/html"),
				"https://blog.example.com/p/two": (post_page("Two"), "text/html"),
				"https://blog.example.com/page/2": (INDEX_2, "text/html"),
				"https://blog.example.com/p/three": (post_page("Three"), "text/html"),
			},
		)

	def test_inspect_page_finds_feeds_post_links_and_the_next_page(self):
		page = json.loads(import_tools.inspect_page(None, {"url": "https://blog.example.com/"}))
		self.assertEqual(page["feeds"][0]["url"], "https://blog.example.com/index.xml")
		group = page["post_link_groups"][0]
		self.assertEqual((group["pattern"], group["count"]), ("/p/*", 2))
		self.assertEqual(group["selector"], "article.post h2 a")
		self.assertEqual(page["next_page_links"][0]["url"], "https://blog.example.com/page/2")

	def test_try_source_shows_the_first_posts(self):
		result = json.loads(import_tools.try_source(None, {"source": RECIPE}))
		self.assertEqual(
			result["first_index_page"], {"post_links": 2, "next_page": "https://blog.example.com/page/2"}
		)
		self.assertEqual([post["title"] for post in result["sample_records"]], ["One", "Two", "Three"])
		self.assertEqual(result["sample_records"][0]["values"]["body"]["text"], "About One")

	def test_start_asks_the_user_first(self):
		frappe.set_user("Administrator")
		with patch.object(import_tools.pending, "request_confirmation") as request:
			self.assertIsNone(
				import_tools.request_start_import(
					None, {"source": RECIPE, "collection": self.collection.name}
				)
			)
		_ctx, kind, summary, payload = request.call_args.args
		self.assertEqual(kind, "blog_import_start")
		self.assertIn(f"from blog.example.com into {self.collection.label} as drafts", summary)
		self.assertEqual(payload["field_map"]["body"], "body")

	def test_start_declines_a_user_with_no_access_role(self):
		"""An import makes entries, so the access roles that make entries may import."""
		frappe.set_user(OUTSIDER)
		with patch.object(import_tools.pending, "request_confirmation") as request:
			answer = import_tools.request_start_import(
				None, {"source": RECIPE, "collection": self.collection.name}
			)
		self.assertTrue(answer.startswith("DECLINED"))
		request.assert_not_called()

	def test_start_declines_and_says_what_a_required_field_lacks(self):
		self.collection.update_fields(add=[{"label": "Byline", "fieldtype": "Data", "reqd": 1}])
		with patch.object(import_tools.pending, "request_confirmation") as request:
			answer = import_tools.request_start_import(
				None, {"source": RECIPE, "collection": self.collection.name}
			)
		self.assertIn("Byline is required", answer)
		request.assert_not_called()

	def test_approved_import_is_queued(self):
		frappe.set_user("Administrator")
		payload = {"source": RECIPE, "collection": self.collection.name, "field_map": {"body": "body"}}
		with patch("frappe.enqueue_doc") as enqueue:
			answer = actions.apply_start_import(payload)
		name = enqueue.call_args.args[1]
		self.addCleanup(frappe.delete_doc, "Builder Collection Import", name, force=True)
		self.assertIn(name, answer)
		self.assertEqual(frappe.db.get_value("Builder Collection Import", name, "status"), "Queued")
