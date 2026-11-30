from unittest.mock import patch

import frappe

from builder_collections import api
from builder_collections.collections.registry import IMPORT_DOCTYPE
from builder_collections.imports.importer import Importer
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry
from builder_collections.tests.imports.fake_web import serve
from builder_collections.tests.imports.test_importer import BLOG_FIELDS
from builder_collections.tests.imports.test_sources import RSS

FEED = {"type": "feed", "url": "https://blog.example.com/index.xml"}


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
		with patch.object(
			Importer, "import_record", side_effect=[frappe.ValidationError("Broken"), "imported"]
		):
			blog_import.run()
		blog_import.reload()
		self.assertEqual(blog_import.status, "Done")
		self.assertEqual((blog_import.imported, blog_import.failed), (1, 2))
		self.assertIn("https://blog.example.com/posts/hello-world/: Broken", blog_import.log)

	def test_the_log_and_the_counts_are_saved_while_it_runs(self):
		blog_import, saved = self.make_import(), []
		save_progress = blog_import.save_progress

		def save_and_read(*args):
			save_progress(*args)
			saved.append(frappe.db.get_value(IMPORT_DOCTYPE, blog_import.name, ["status", "failed", "log"]))

		with (
			patch.object(blog_import, "save_progress", save_and_read),
			patch.object(
				Importer, "import_record", side_effect=[frappe.ValidationError("Broken"), "imported"]
			),
		):
			blog_import.run()
		status, failed, log = saved[0]
		self.assertEqual((status, failed), ("Running", 1))
		self.assertIn("hello-world/: Broken", log)
		# the feed item with no link comes before the second post
		self.assertEqual([row[1] for row in saved], [1, 2, 2])

	def test_a_source_that_cannot_be_read_fails_the_import(self):
		blog_import = self.make_import({"type": "feed", "url": "https://blog.example.com/gone.xml"})
		blog_import.run()
		blog_import.reload()
		self.assertEqual(blog_import.status, "Failed")
		self.assertIn("HTTP 404", blog_import.log)

	def test_a_bad_import_is_refused_before_it_is_queued(self):
		with self.subTest("an unknown source"), self.assertRaises(frappe.ValidationError):
			self.make_import({"type": "nowhere"})
		self.collection.update_fields(add=[{"label": "Byline", "fieldtype": "Data", "reqd": 1}])
		with self.subTest("a required field with no value"), self.assertRaises(frappe.ValidationError):
			self.make_import()

	def test_running_again_retries_what_failed(self):
		first = self.make_import()
		first.run()
		with patch("frappe.enqueue_doc"):
			started = api.rerun_import(first.name)
		self.addCleanup(frappe.delete_doc, IMPORT_DOCTYPE, started["name"], force=True)

		again = frappe.get_doc(IMPORT_DOCTYPE, started["name"])
		self.assertEqual((again.collection, again.source), (first.collection, first.source))
		again.run()
		again.reload()
		# the posts the first run imported are skipped, so only failures are tried again
		self.assertEqual((again.imported, again.skipped), (0, first.imported + first.skipped))

	def test_deleting_the_collection_deletes_its_imports(self):
		done = self.make_import()
		done.db_set("status", "Done")
		self.delete_collection(self.collection.name)
		self.assertFalse(frappe.db.exists(IMPORT_DOCTYPE, done.name))

	def test_a_collection_with_a_running_import_is_not_deleted(self):
		self.make_import()
		with self.assertRaisesRegex(frappe.ValidationError, "is running"):
			self.delete_collection(self.collection.name)
		self.assertTrue(frappe.db.exists(self.collection.doctype, self.collection.name))
