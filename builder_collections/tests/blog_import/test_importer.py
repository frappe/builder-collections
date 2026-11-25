import frappe

from builder_collections.blog_import.importer import Importer
from builder_collections.blog_import.sources.base import ImportedPost
from builder_collections.collections.registry import ENTRY_DOCTYPE
from builder_collections.tests.blog_import.fake_web import PNG, serve
from builder_collections.tests.fixtures import CollectionsTestCase

BLOG_FIELDS = [
	{"label": "Body", "fieldtype": "Text Editor"},
	{"label": "Cover", "fieldtype": "Attach Image"},
	{"label": "Published On", "fieldtype": "Date"},
]

BODY = """<p>See <a href="/about">about</a>.</p><img src="/a.png" srcset="/a-2x.png 2x">
<img data-src="/lazy.png" src="data:image/gif;base64,R0lGOD"><script>alert(1)</script>"""


def make_post(**values) -> ImportedPost:
	return ImportedPost(
		**{
			"title": "Hello World",
			"source_url": "https://jane.dev/posts/hello-world/",
			"body": BODY,
			"cover_image": "/a.png",
			**values,
		}
	)


class TestImporter(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(BLOG_FIELDS)
		self.session = serve(
			self,
			{"https://jane.dev/a.png": (PNG, "image/png"), "https://jane.dev/lazy.png": (PNG, "image/png")},
		)

	def get_entry(self, slug: str):
		name = frappe.db.get_value(ENTRY_DOCTYPE, {"collection": self.collection.name, "slug": slug})
		return frappe.get_doc(ENTRY_DOCTYPE, name)

	def test_picks_fields_by_type(self):
		importer = Importer(self.collection)
		self.assertEqual(
			importer.field_map, {"body": "body", "cover_image": "cover", "published_on": "published_on"}
		)

	def test_saves_a_draft_with_site_copies_of_the_images(self):
		self.assertTrue(Importer(self.collection).import_post(make_post()))
		entry = self.get_entry("hello-world")
		self.assertEqual(entry.title, "Hello World")
		self.assertEqual(entry.published, 0)
		body = entry.values["body"]
		self.assertIn('href="https://jane.dev/about"', body)
		self.assertNotIn("<script", body)
		self.assertNotIn("srcset", body)
		self.assertNotIn("jane.dev/a.png", body)
		self.assertNotIn("data:image", body)
		self.assertTrue(entry.values["cover"].startswith("/files/"))
		self.assertIn(f'src="{entry.values["cover"]}"', body)
		# the cover and the first body image are one download
		self.assertEqual(self.session.requested.count("https://jane.dev/a.png"), 1)

	def test_skips_a_post_whose_slug_the_collection_has(self):
		importer = Importer(self.collection)
		self.assertTrue(importer.import_post(make_post()))
		self.assertFalse(importer.import_post(make_post(title="Changed")))
		self.assertEqual(self.get_entry("hello-world").title, "Hello World")

	def test_keeps_the_remote_url_of_an_image_it_cannot_copy(self):
		importer = Importer(self.collection)
		importer.import_post(make_post(cover_image="/missing.png", body=""))
		self.assertEqual(self.get_entry("hello-world").values["cover"], "https://jane.dev/missing.png")
		self.assertIn("https://jane.dev/missing.png", importer.failures[0])

	def test_refuses_a_field_of_the_wrong_type(self):
		with self.assertRaises(frappe.ValidationError):
			Importer(self.collection, {"body": "cover"})
		with self.assertRaises(frappe.ValidationError):
			Importer(self.collection, {"author": "body"})
