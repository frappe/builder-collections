import frappe

from builder_collections.collections.registry import ENTRY_DOCTYPE
from builder_collections.imports.importer import Importer
from builder_collections.imports.records import Column, ImportedRecord, get_blog_columns
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry
from builder_collections.tests.imports.fake_web import PNG, serve

BLOG_FIELDS = [
	{"label": "Body", "fieldtype": "Text Editor"},
	{"label": "Cover", "fieldtype": "Attach Image"},
	{"label": "Published On", "fieldtype": "Date"},
]
FEED_COLUMNS = get_blog_columns("body", "excerpt", "cover_image", "published_on", "author", "tags")

BODY = """<p>See <a href="/about">about</a>.</p><img src="/a.png" srcset="/a-2x.png 2x">
<img data-src="/lazy.png" src="data:image/gif;base64,R0lGOD"><script>alert(1)</script>
<img src="https://tracker.example.com/pixel" width="1" height="1">"""


def make_post(title: str = "Hello World", slug: str | None = None, **values) -> ImportedRecord:
	return ImportedRecord(
		title=title,
		slug=slug,
		source_url="https://blog.example.com/posts/hello-world/",
		values={"body": BODY, "cover_image": "/a.png", **values},
	)


class ImporterTestCase(CollectionsTestCase):
	def get_entry(self, collection, slug: str):
		name = frappe.db.get_value(ENTRY_DOCTYPE, {"collection": collection.name, "slug": slug})
		return frappe.get_doc(ENTRY_DOCTYPE, name)


class TestImporter(ImporterTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(BLOG_FIELDS)
		self.session = serve(
			self,
			{
				"https://blog.example.com/a.png": (PNG, "image/png"),
				"https://blog.example.com/lazy.png": (PNG, "image/png"),
			},
		)

	def test_maps_columns_by_name_then_by_type(self):
		importer = Importer(self.collection, FEED_COLUMNS)
		self.assertEqual(
			importer.field_map, {"body": "body", "cover_image": "cover", "published_on": "published_on"}
		)

	def test_saves_a_draft_with_clean_html_and_site_copies_of_the_images(self):
		self.assertEqual(Importer(self.collection, FEED_COLUMNS).import_record(make_post()), "imported")
		entry = self.get_entry(self.collection, "hello-world")
		self.assertEqual((entry.title, entry.published), ("Hello World", 0))
		body = entry.values["body"]
		self.assertIn('href="https://blog.example.com/about"', body)
		for removed in ("<script", "srcset", "blog.example.com/a.png", "data:image", "tracker.example.com"):
			self.assertNotIn(removed, body)
		self.assertTrue(entry.values["cover"].startswith("/files/"))
		# the cover and the first body image are one download
		self.assertEqual(self.session.requested.count("https://blog.example.com/a.png"), 1)

	def test_skips_or_updates_an_entry_whose_slug_the_collection_has(self):
		Importer(self.collection, FEED_COLUMNS).import_record(make_post())
		self.assertEqual(
			Importer(self.collection, FEED_COLUMNS).import_record(make_post("Changed")), "skipped"
		)
		self.assertEqual(self.get_entry(self.collection, "hello-world").title, "Hello World")

		updater = Importer(self.collection, FEED_COLUMNS, update_existing=True)
		self.assertEqual(updater.import_record(make_post("Changed")), "updated")
		self.assertEqual(self.get_entry(self.collection, "hello-world").title, "Changed")

	def test_refuses_a_map_that_cannot_work(self):
		for field_map in ({"body": "cover"}, {"author": "body"}, {"nothing": "body"}, {"body": "colour"}):
			with self.subTest(field_map=field_map), self.assertRaises(frappe.ValidationError):
				Importer(self.collection, FEED_COLUMNS, field_map).assert_ready()


class TestImportChecks(ImporterTestCase):
	"""A required field gets a value for every entry before the import starts. A reference matches the
	source's names to entries by title, and the user chooses what the other names become."""

	def setUp(self):
		super().setUp()
		self.authors = self.make_collection()
		self.sam = make_entry(self.authors.name, title="Sam Lee", slug="sam-lee")
		self.posts = self.make_collection(
			[
				{"label": "Content", "fieldtype": "Text Editor"},
				{"label": "Author", "fieldtype": "Link", "options": self.authors.name, "reqd": 1},
			]
		)
		# as preview_source gives it: two posts, one by an author with no entry
		self.preview = {
			"column_values": {"author": ["Alex Rivera", "sam lee"]},
			"read": 2,
			"filled": {"author": 2},
		}

	def import_post(self, importer: Importer, author: str | None = None) -> str:
		importer.import_record(make_post(body="<p>Hi</p>", cover_image=None, author=author))
		return self.get_entry(self.posts, "hello-world").values["author"]

	def test_a_required_field_with_no_value_stops_the_import(self):
		importer = Importer(self.posts, FEED_COLUMNS, {"body": "content"})
		self.assertIn("Author is required", importer.get_problems()[0])
		with self.assertRaises(frappe.ValidationError):
			importer.assert_ready()

	def test_names_with_no_entry_are_reported_before_the_import(self):
		check = Importer(self.posts, FEED_COLUMNS).get_check(self.preview)
		self.assertEqual(check["field_map"]["author"], "author")
		self.assertEqual(check["unmatched"], {"author": ["Alex Rivera"]})
		self.assertEqual(check["problems"][0]["field"], "author")

	def test_missing_names_are_created_once(self):
		importer = Importer(self.posts, FEED_COLUMNS, create_missing=["author"])
		self.assertEqual(importer.get_problems(self.preview), [])
		first = self.import_post(importer, "Alex Rivera")
		frappe.delete_doc(ENTRY_DOCTYPE, self.get_entry(self.posts, "hello-world").name)
		self.assertEqual(self.import_post(importer, "Alex Rivera"), first)
		self.assertEqual(
			frappe.db.get_value(ENTRY_DOCTYPE, first, ["title", "published"]), ("Alex Rivera", 0)
		)

	def test_one_entry_stands_in_for_names_and_gaps(self):
		gaps = {"column_values": {}, "read": 2, "filled": {"author": 0}}
		self.assertEqual(Importer(self.posts, FEED_COLUMNS).get_check(gaps)["gaps"], {"author": 2})

		importer = Importer(self.posts, FEED_COLUMNS, defaults={"author": "Sam Lee"})
		self.assertEqual(importer.get_problems(self.preview), [])
		self.assertEqual(importer.get_problems(gaps), [])
		self.assertEqual(self.import_post(importer, "Alex Rivera"), self.sam)

	def test_posts_by_different_authors_some_missing(self):
		"""Each post keeps its own author, a new name becomes one entry, and a post with none gets the default."""
		preview = {
			"column_values": {"author": ["Sam Lee", "Alex Rivera"]},
			"read": 3,
			"filled": {"author": 2},
		}
		importer = Importer(
			self.posts, FEED_COLUMNS, defaults={"author": "Sam Lee"}, create_missing=["author"]
		)
		self.assertEqual(importer.get_problems(preview), [])

		for slug, author in (("one", "Sam Lee"), ("two", "Alex Rivera"), ("three", None)):
			importer.import_record(
				make_post(slug.title(), slug, body="<p>Hi</p>", cover_image=None, author=author)
			)

		authors = [self.get_entry(self.posts, slug).values["author"] for slug in ("one", "two", "three")]
		self.assertEqual((authors[0], authors[2]), (self.sam, self.sam))
		self.assertEqual(frappe.db.get_value(ENTRY_DOCTYPE, authors[1], "title"), "Alex Rivera")


class TestReferencesWithinAnImport(ImporterTestCase):
	"""Posts that name other posts of the same import, such as related posts, in either order."""

	def test_posts_that_name_each_other_are_linked_once_all_exist(self):
		posts = self.make_collection([{"label": "Body", "fieldtype": "Text Editor"}])
		posts.update_fields(add=[{"label": "Related", "fieldtype": "Link", "options": posts.name}])
		posts = frappe.get_doc(posts.doctype, posts.name)
		columns = [*get_blog_columns("body"), Column("related", "Related")]
		records = [
			ImportedRecord("First", {"body": "<p>1</p>", "related": "Second"}, slug="first"),
			ImportedRecord("Second", {"body": "<p>2</p>", "related": "First"}, slug="second"),
		]
		importer = Importer(posts, columns, create_missing=["related"])
		preview = {"column_values": {"related": ["Second", "First"]}, "record_names": ["First", "Second"]}
		self.assertEqual(importer.get_check(preview)["unmatched"], {})

		for record in records:
			self.assertEqual(importer.import_record(record), "imported")
		importer.resolve_pending()

		first, second = (self.get_entry(posts, slug) for slug in ("first", "second"))
		self.assertEqual((first.values["related"], second.values["related"]), (second.name, first.name))
		# nothing was made from a name alone, so the second post kept its body
		self.assertEqual(frappe.db.count(ENTRY_DOCTYPE, {"collection": posts.name}), 2)
		self.assertEqual(second.values["body"], "<p>2</p>")
