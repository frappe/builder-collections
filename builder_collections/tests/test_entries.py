# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import os
from io import BytesIO
from unittest.mock import patch

import frappe
from PIL import Image

from builder_collections import entries_api
from builder_collections.collections.entries import find_referencing_entry
from builder_collections.collections.registry import ENTRY_DOCTYPE, FIELD_DOCTYPE
from builder_collections.patches import attach_files_to_entries
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry


def get_data(name: str) -> dict:
	return frappe.parse_json(frappe.db.get_value(ENTRY_DOCTYPE, name, "data"))


class TestEntryValues(CollectionsTestCase):
	"""Frappe checks a DocType's fields on save. An entry's own fields are keys of `data`, so the entry checks them."""

	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(
			[
				{"label": "Author", "fieldtype": "Data", "reqd": 1},
				{"label": "Views", "fieldtype": "Int"},
				{"label": "Featured", "fieldtype": "Check"},
				{"label": "Published On", "fieldtype": "Date"},
				{"label": "Body", "fieldtype": "Text Editor"},
			]
		)

	def make(self, **values) -> str:
		return make_entry(self.collection.name, title="Post", slug="post", author="Jane", **values)

	def test_values_are_kept_in_their_types(self):
		name = self.make(views="12", featured="1", published_on="2026-11-19")

		self.assertEqual(
			get_data(name),
			{"author": "Jane", "views": 12, "featured": 1, "published_on": "2026-11-19"},
		)

	def test_a_field_the_collection_lacks_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self.make(colour="red")

	def test_a_missing_required_value_is_refused_as_frappe_words_it(self):
		with self.assertRaises(frappe.MandatoryError) as raised:
			make_entry(self.collection.name, title="Post", slug="post")

		self.assertIn(f"Value missing for {self.collection.name}: Author", str(raised.exception))

	def test_rich_text_loses_its_scripts(self):
		name = self.make(body="<p>Hi</p><script>steal()</script>")

		self.assertEqual(get_data(name)["body"], "<p>Hi</p>")

	def test_plain_text_longer_than_frappe_allows_is_refused(self):
		with self.assertRaises(frappe.CharacterLengthExceededError):
			make_entry(self.collection.name, title="Post", slug="post", author="x" * 141)

	def test_a_slug_is_unique_in_its_collection_only(self):
		self.make()
		other = self.make_collection()

		with self.assertRaises(frappe.UniqueValidationError):
			self.make()
		self.assertTrue(make_entry(other.name, title="Post", slug="post"))


class TestEntryReferences(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		self.tags = self.make_collection()
		self.news = make_entry(self.tags.name, title="News", slug="news")
		self.posts = self.make_collection(
			[
				{"label": "Topic", "fieldtype": "Link", "options": self.tags.name},
				{"label": "Tags", "fieldtype": "Table MultiSelect", "options": self.tags.name},
			]
		)

	def test_a_reference_to_a_missing_entry_is_refused(self):
		for values in ({"topic": "no-such-entry"}, {"tags": [self.news, "no-such-entry"]}):
			with self.subTest(values=values), self.assertRaises(frappe.LinkValidationError):
				make_entry(self.posts.name, title="Hello", slug="hello", **values)

	def test_a_multi_reference_takes_names_or_rows(self):
		name = make_entry(self.posts.name, title="Hello", slug="hello", tags=[{"entry": self.news}])

		self.assertEqual(get_data(name), {"tags": [self.news]})

	def test_an_entry_that_a_reference_holds_cannot_be_deleted(self):
		for values in ({"topic": self.news}, {"tags": [self.news]}):
			with self.subTest(values=values):
				holder = make_entry(self.posts.name, title="Hello", slug="hello", **values)

				with self.assertRaises(frappe.LinkExistsError):
					frappe.delete_doc(ENTRY_DOCTYPE, self.news)
				frappe.delete_doc(ENTRY_DOCTYPE, holder)

		frappe.delete_doc(ENTRY_DOCTYPE, self.news)
		self.assertFalse(frappe.db.exists(ENTRY_DOCTYPE, self.news))

	def test_a_bulk_delete_reads_the_referencing_fields_once(self):
		names = [make_entry(self.tags.name, title=title, slug=title) for title in ("a", "b", "c")]

		with patch("frappe.get_all", wraps=frappe.get_all) as get_all:
			entries_api.delete_entries(self.tags.name, names)

		field_reads = [call for call in get_all.call_args_list if call.args[0] == FIELD_DOCTYPE]
		self.assertEqual(len(field_reads), 1)

	def test_a_field_added_in_the_same_request_still_blocks_a_delete(self):
		self.assertIsNone(find_referencing_entry(self.tags.name, self.news))
		picks = self.make_collection([{"label": "Pick", "fieldtype": "Link", "options": self.tags.name}])
		make_entry(picks.name, title="Hello", slug="hello", pick=self.news)

		with self.assertRaises(frappe.LinkExistsError):
			frappe.delete_doc(ENTRY_DOCTYPE, self.news)

	def test_a_collection_that_a_reference_links_to_cannot_be_deleted(self):
		with self.assertRaises(frappe.ValidationError):
			self.tags.delete()


def get_attached_to(file) -> tuple:
	fields = ["attached_to_doctype", "attached_to_name", "attached_to_field"]
	return frappe.db.get_value("File", file.name, fields)


class TestEntryImages(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection([{"label": "Cover", "fieldtype": "Attach Image"}])

	def upload_image(self):
		"""As the image field uploads: a public File that belongs to no document. Frappe gives files with the
		same content one URL, so each image gets its own color."""
		content = BytesIO()
		Image.new("RGB", (1, 1), tuple(os.urandom(3))).save(content, "PNG")
		file = frappe.get_doc({"doctype": "File", "file_name": "cover.png", "content": content.getvalue()})
		file.insert()
		self.addCleanup(frappe.delete_doc, "File", file.name, ignore_missing=True, ignore_permissions=True)
		return file

	def test_an_uploaded_image_is_attached_to_its_entry(self):
		first, second = self.upload_image(), self.upload_image()
		name = make_entry(self.collection.name, title="Post", slug="post", cover=first.file_url)

		entry = frappe.get_doc(ENTRY_DOCTYPE, name)
		entry.set_values({"cover": second.file_url})
		entry.save()

		for file in (first, second):
			self.assertEqual(get_attached_to(file), (ENTRY_DOCTYPE, name, "cover"))

	def test_deleting_an_entry_deletes_its_images(self):
		cover = self.upload_image()
		name = make_entry(self.collection.name, title="Post", slug="post", cover=cover.file_url)

		frappe.delete_doc(ENTRY_DOCTYPE, name)

		self.assertFalse(frappe.db.exists("File", cover.name))

	def test_the_files_of_a_moved_entry_move_with_it(self):
		cover = self.upload_image()
		name = make_entry(self.collection.name, title="Post", slug="post", cover=cover.file_url)
		# as the move left it: attached to the record of the collection's old DocType
		left = {
			"attached_to_doctype": self.collection.name,
			"attached_to_name": name,
			"attached_to_field": "cover",
		}
		frappe.db.set_value("File", cover.name, left)

		attach_files_to_entries.execute()

		self.assertEqual(get_attached_to(cover), (ENTRY_DOCTYPE, name, "cover"))
