from unittest.mock import patch

import frappe

from builder_collections.blog_import.importer import Importer
from builder_collections.tests.blog_import.fake_web import serve
from builder_collections.tests.blog_import.test_importer import BLOG_FIELDS
from builder_collections.tests.blog_import.test_sources import RSS
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry

FEED = {"type": "feed", "url": "https://jane.dev/index.xml"}


class TestCollectionImport(CollectionsTestCase):
	"""run() commits after each post, so each test deletes its imports, and the collection takes its entries."""

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.collection = self.make_collection(BLOG_FIELDS)
		serve(self, {FEED["url"]: (RSS, "application/rss+xml")})

	def make_import(self, source: dict = FEED):
		with patch("frappe.enqueue_doc") as enqueue:
			blog_import = frappe.get_doc(
				{
					"doctype": "Builder Collection Import",
					"collection": self.collection.name,
					"source": frappe.as_json(source),
				}
			).insert()
		enqueue.assert_called_once()
		self.addCleanup(frappe.delete_doc, "Builder Collection Import", blog_import.name, force=True)
		return blog_import

	def test_imports_new_posts_and_skips_known_slugs(self):
		make_entry(self.collection.name, title="Old", slug="second")
		blog_import = self.make_import()
		blog_import.run()
		blog_import.reload()
		self.assertEqual(blog_import.status, "Done")
		self.assertEqual((blog_import.imported, blog_import.skipped, blog_import.failed), (1, 1, 1))
		# the feed item with no link
		self.assertIn("no link or title", blog_import.log)

	def test_a_failed_post_does_not_stop_the_others(self):
		blog_import = self.make_import()
		with patch.object(Importer, "import_post", side_effect=[frappe.ValidationError("Broken"), True]):
			blog_import.run()
		blog_import.reload()
		self.assertEqual(blog_import.status, "Done")
		self.assertEqual((blog_import.imported, blog_import.failed), (1, 2))
		self.assertIn("https://jane.dev/posts/hello-world/: Broken", blog_import.log)

	def test_a_source_that_cannot_be_read_fails_the_import(self):
		blog_import = self.make_import({"type": "feed", "url": "https://jane.dev/gone.xml"})
		blog_import.run()
		blog_import.reload()
		self.assertEqual(blog_import.status, "Failed")
		self.assertIn("HTTP 404", blog_import.log)

	def test_refuses_a_bad_source_before_it_is_queued(self):
		with self.assertRaises(frappe.ValidationError):
			self.make_import({"type": "medium"})
