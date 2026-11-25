"""Bob's handlers, called as the agent loop calls them. Builder's Tool list needs the agent hooks branch,
so these tests leave agent/tools.py alone."""

import json
from unittest.mock import patch

import frappe
from bs4 import BeautifulSoup

from builder_collections.agent import actions, context, import_tools
from builder_collections.agent.page_inspector import PageInspector
from builder_collections.tests.blog_import.fake_web import serve
from builder_collections.tests.blog_import.test_importer import BLOG_FIELDS
from builder_collections.tests.blog_import.test_sources import INDEX, INDEX_2, RECIPE, post_page
from builder_collections.tests.fixtures import CollectionsTestCase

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
				"https://jane.dev/": (INDEX_WITH_FEED, "text/html"),
				"https://jane.dev/p/one": (post_page("One"), "text/html"),
				"https://jane.dev/p/two": (post_page("Two"), "text/html"),
				"https://jane.dev/page/2": (INDEX_2, "text/html"),
				"https://jane.dev/p/three": (post_page("Three"), "text/html"),
			},
		)

	def test_inspect_page_finds_feeds_post_links_and_the_next_page(self):
		page = json.loads(import_tools.inspect_page(None, {"url": "https://jane.dev/"}))
		self.assertEqual(page["feeds"][0]["url"], "https://jane.dev/index.xml")
		group = page["post_link_groups"][0]
		self.assertEqual((group["pattern"], group["count"]), ("/p/*", 2))
		self.assertEqual(group["selector"], "article.post h2 a")
		self.assertEqual(page["next_page_links"][0]["url"], "https://jane.dev/page/2")

	def test_date_folders_make_one_group(self):
		links = (
			'<a href="/blog/2024/01/02/a">A</a><a href="/blog/2023/05/06/b">B</a><a href="/about">About</a>'
		)
		groups = PageInspector(BeautifulSoup(links, "lxml"), "https://jane.dev/").get_link_groups()
		self.assertEqual([(group["pattern"], group["count"]) for group in groups], [("/blog/*/*/*/*", 2)])

	def test_inspect_page_finds_the_post_body(self):
		page = json.loads(import_tools.inspect_page(None, {"url": "https://jane.dev/p/one"}))
		self.assertEqual(page["meta"]["og:image"], "/One.png")
		self.assertIn({"selector": "div.content", "paragraphs": 1}, page["content_candidates"])
		self.assertEqual(page["time_tags"][0]["datetime"], "2024-05-06")

	def test_try_source_shows_the_first_posts(self):
		result = json.loads(import_tools.try_source(None, {"source": RECIPE}))
		self.assertEqual(
			result["first_index_page"], {"post_links": 2, "next_page": "https://jane.dev/page/2"}
		)
		self.assertEqual([post["title"] for post in result["sample_posts"]], ["One", "Two", "Three"])
		self.assertEqual(result["sample_posts"][0]["body_start"], "About One")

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
		self.assertIn(f"from jane.dev into {self.collection.label} as drafts", summary)
		self.assertEqual(payload["field_map"]["body"], "body")

	def test_start_declines_a_collections_editor(self):
		"""Imports are for System and Website Managers. A Collections editor can write entries, not imports."""
		with patch.object(import_tools.pending, "request_confirmation") as request:
			answer = import_tools.request_start_import(
				None, {"source": RECIPE, "collection": self.collection.name}
			)
		self.assertTrue(answer.startswith("DECLINED"))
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

	def test_context_is_for_the_dashboard_chat_only(self):
		self.assertIn("blog_import_inspect_page", context.get_agent_context(None))
		self.assertIsNone(context.get_agent_context("some-page"))
