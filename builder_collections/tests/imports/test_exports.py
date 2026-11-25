"""Sources that read an uploaded file: a CSV, a WordPress export and a Medium export."""

import io
import zipfile

import frappe

from builder_collections.collections.registry import ENTRY_DOCTYPE
from builder_collections.imports.importer import Importer
from builder_collections.imports.sources import get_source
from builder_collections.tests.fixtures import CollectionsTestCase

WXR = """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/"
 xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:wp="http://wordpress.org/export/1.2/"><channel>
<wp:wxr_version>1.2</wp:wxr_version>
<wp:author><wp:author_login>jane</wp:author_login><wp:author_display_name>Jane Doe</wp:author_display_name></wp:author>
<item><title>Hello</title><link>https://wp.example.com/hello/</link><dc:creator>jane</dc:creator>
<content:encoded><![CDATA[First line
second line

Next paragraph]]></content:encoded><excerpt:encoded><![CDATA[A short one]]></excerpt:encoded>
<wp:post_id>1</wp:post_id><wp:post_date>2024-01-02 10:00:00</wp:post_date><wp:post_date_gmt>2024-01-02 04:30:00</wp:post_date_gmt>
<wp:post_name>hello-there</wp:post_name><wp:status>publish</wp:status><wp:post_type>post</wp:post_type>
<category domain="category" nicename="travel"><![CDATA[Travel]]></category>
<category domain="post_tag" nicename="india"><![CDATA[India]]></category>
<wp:postmeta><wp:meta_key>_thumbnail_id</wp:meta_key><wp:meta_value>9</wp:meta_value></wp:postmeta></item>
<item><title>Cover</title><wp:post_id>9</wp:post_id><wp:post_type>attachment</wp:post_type>
<wp:attachment_url>https://wp.example.com/cover.jpg</wp:attachment_url></item>
<item><title>About</title><wp:post_type>page</wp:post_type><wp:status>publish</wp:status></item>
<item><title>Gone</title><wp:post_type>post</wp:post_type><wp:status>trash</wp:status></item>
</channel></rss>"""

MEDIUM_POST = """<html><body><article class="h-entry"><header><h1 class="p-name">Trek in the Hills</h1></header>
<section data-field="subtitle" class="p-summary">Up and down</section>
<section data-field="body" class="e-content"><h3 class="graf--title">Trek in the Hills</h3>
<figure><img src="https://cdn.example.com/max/800/1.jpeg"></figure><p>We walked.</p></section>
<footer><p>By <a href="https://medium.example.com/@jane" class="p-author h-card">Jane Doe</a> on
<time class="dt-published" datetime="2026-11-11T05:00:00.000Z">November 11, 2026</time>.</p>
<p><a href="https://medium.example.com/@jane/trek-in-the-hills-0a1b2c3d4e5f" class="p-canonical">Canonical link</a></p>
</footer></article></body></html>"""


class TestFileSources(CollectionsTestCase):
	def upload(self, content: bytes, file_name: str) -> str:
		"""As the import dialog uploads an export: a private File of the current user."""
		file = frappe.get_doc(
			{"doctype": "File", "file_name": file_name, "content": content, "is_private": 1}
		).insert()
		self.addCleanup(frappe.delete_doc, "File", file.name, ignore_missing=True, ignore_permissions=True)
		return file.file_url

	def test_a_csv_import_adds_each_row_with_a_title(self):
		collection = self.make_collection([{"label": "Views", "fieldtype": "Int"}])
		content = b"Title,Views,Colour,ID\nFirst,1,,x1\nSecond,2,,x2\n,3,,x3\n"
		source = get_source({"type": "csv", "file_url": self.upload(content, "posts.csv")})
		importer = Importer(collection, source.columns)

		results = [importer.import_record(record) for record in source.get_records()]

		self.assertEqual([column.name for column in source.columns], ["Views", "Colour"])
		self.assertEqual(importer.field_map, {"Views": "views"})
		self.assertEqual(results, ["imported", "imported"])
		self.assertIn("Row 4 has no title", source.failures[0])
		name = frappe.db.get_value(ENTRY_DOCTYPE, {"collection": collection.name, "slug": "second"})
		self.assertEqual(frappe.get_doc(ENTRY_DOCTYPE, name).values, {"views": 2})

	def test_a_wordpress_export_gives_its_posts_with_authors_terms_and_covers(self):
		source = get_source({"type": "wordpress", "file_url": self.upload(WXR.encode(), "blog.xml")})

		[post] = source.get_records()

		self.assertEqual((post.title, post.entry_slug), ("Hello", "hello-there"))
		self.assertEqual(post.values["body"], "<p>First line<br>second line</p><p>Next paragraph</p>")
		self.assertEqual(post.values["excerpt"], "A short one")
		self.assertEqual(post.values["author"], "Jane Doe")
		self.assertEqual((post.values["categories"], post.values["tags"]), (["Travel"], ["India"]))
		self.assertEqual(post.values["cover_image"], "https://wp.example.com/cover.jpg")
		self.assertEqual(post.values["published_on"].isoformat(), "2024-01-02T04:30:00")

	def test_a_medium_export_gives_its_published_posts(self):
		archive = io.BytesIO()
		with zipfile.ZipFile(archive, "w") as zip_file:
			zip_file.writestr("posts/2026-11-11_Trek-in-the-Hills-0a1b2c3d4e5f.html", MEDIUM_POST)
			zip_file.writestr("posts/draft_Unfinished-123.html", MEDIUM_POST)
			zip_file.writestr("profile/profile.html", "<html></html>")
		source = get_source({"type": "medium", "file_url": self.upload(archive.getvalue(), "medium.zip")})

		[post] = source.get_records()

		self.assertEqual(post.title, "Trek in the Hills")
		self.assertEqual(post.entry_slug, "trek-in-the-hills-0a1b2c3d4e5f")
		self.assertNotIn("graf--title", post.values["body"])
		self.assertIn("<p>We walked.</p>", post.values["body"])
		self.assertEqual(post.values["cover_image"], "https://cdn.example.com/max/800/1.jpeg")
		self.assertEqual((post.values["excerpt"], post.values["author"]), ("Up and down", "Jane Doe"))
		self.assertEqual(post.values["published_on"].date().isoformat(), "2026-11-11")
