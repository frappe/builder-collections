# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_collections import entries_api
from builder_collections.collections.registry import ENTRY_DOCTYPE
from builder_collections.tests.fixtures import OUTSIDER, CollectionsTestCase, make_entry


class TestEntriesApi(CollectionsTestCase):
	"""What the dashboard's entries list, entry form and Actions menu ask for."""

	def setUp(self):
		super().setUp()
		self.collection = self.make_collection(
			[{"label": "Views", "fieldtype": "Int"}, {"label": "Author", "fieldtype": "Data"}]
		)
		self.names = {
			title: make_entry(
				self.collection.name, title=title, slug=title.lower(), views=views, author=author
			)
			for title, views, author in (("Nine", 9, "Jane"), ("Ten", 10, "John"), ("Hundred", 100, None))
		}

	def list_titles(self, **query) -> list[str]:
		rows = entries_api.get_entries(self.collection.name, fields=["name", "title", "views"], **query)
		return [row["title"] for row in rows]

	def test_a_field_filters_and_sorts_by_its_value(self):
		self.assertEqual(
			self.list_titles(filters=[["views", ">", 9]], order_by="views asc"), ["Ten", "Hundred"]
		)
		self.assertEqual(self.list_titles(order_by="views desc"), ["Hundred", "Ten", "Nine"])
		self.assertEqual(self.list_titles(filters=[["author", "like", "%JO%"]]), ["Ten"])
		self.assertEqual(self.list_titles(filters=[["author", "is", "not set"]]), ["Hundred"])
		self.assertEqual(entries_api.get_entry_count(self.collection.name, [["views", ">=", 10]]), 2)

	def test_a_reference_searches_and_filters_its_own_collection_only(self):
		tags = self.make_collection()
		news = make_entry(tags.name, title="News", slug="news")
		make_entry(self.make_collection().name, title="Newsletter", slug="newsletter")
		posts = self.make_collection([{"label": "Topic", "fieldtype": "Link", "options": tags.name}])
		make_entry(posts.name, title="Tagged", slug="tagged", topic=news)
		make_entry(posts.name, title="Untagged", slug="untagged")

		self.assertEqual(
			entries_api.search_link(tags.name, "new"), [{"value": news, "label": "News", "description": ""}]
		)
		rows = entries_api.get_entries(posts.name, fields=["title"], filters=[["topic", "=", news]])
		self.assertEqual([row["title"] for row in rows], ["Tagged"])
		# any other search is Frappe's own
		frappe.set_user("Administrator")
		self.assertIn("Administrator", [row["value"] for row in entries_api.search_link("User", "admin")])

	def test_a_list_shows_each_entry_with_its_fields(self):
		[row] = entries_api.get_entries(
			self.collection.name, fields=["name", "title", "published", "views"], filters={"slug": "ten"}
		)

		self.assertEqual(
			(row["name"], row["title"], row["published"], row["views"]), (self.names["Ten"], "Ten", 0, 10)
		)

	def test_an_entry_is_saved_with_the_form_values_and_read_flat(self):
		saved = entries_api.save_entry(self.collection.name, {"title": "New", "slug": "new", "views": "3"})
		saved["author"] = "Ann"
		changed = entries_api.save_entry(self.collection.name, saved)

		# the form gets both over HTTP, as JSON
		read = entries_api.get_entry(self.collection.name, saved["name"])
		self.assertEqual(frappe.as_json(read), frappe.as_json(changed))
		self.assertEqual((changed["views"], changed["author"]), (3, "Ann"))

	def test_a_stale_form_is_refused(self):
		entry = entries_api.get_entry(self.collection.name, self.names["Ten"])
		entries_api.save_entry(self.collection.name, {**entry, "views": 11})

		with self.assertRaises(frappe.TimestampMismatchError):
			entries_api.save_entry(self.collection.name, {**entry, "views": 12})

	def test_bulk_edit_and_delete_change_the_chosen_entries(self):
		chosen = [self.names["Nine"], self.names["Ten"]]

		entries_api.update_entries(self.collection.name, chosen, {"author": "Sam", "published": 1})
		entries_api.delete_entries(self.collection.name, [self.names["Nine"]])

		self.assertFalse(frappe.db.exists(ENTRY_DOCTYPE, self.names["Nine"]))
		self.assertEqual(entries_api.get_entry(self.collection.name, self.names["Ten"])["author"], "Sam")

	def test_an_entry_of_another_collection_is_not_found(self):
		other = self.make_collection()
		name = make_entry(other.name, title="Elsewhere", slug="elsewhere")

		with self.assertRaises(frappe.DoesNotExistError):
			entries_api.get_entry(self.collection.name, name)

	def test_an_outsider_cannot_read_or_list(self):
		frappe.set_user(OUTSIDER)

		with self.assertRaises(frappe.PermissionError):
			entries_api.get_entries(self.collection.name)
		with self.assertRaises(frappe.PermissionError):
			entries_api.get_entry(self.collection.name, self.names["Ten"])

	def test_an_export_has_a_column_for_each_shown_field(self):
		entries_api.export_entries(self.collection.name, ["title", "views"], [self.names["Ten"]])

		self.assertEqual(frappe.response["type"], "csv")
		self.assertEqual(frappe.response["result"].splitlines(), ['"Title","Views"', '"Ten",10'])

	def test_references_pick_and_show_entries_by_title(self):
		picks = entries_api.get_reference_entries(self.collection.name)
		titles = entries_api.get_entry_titles(self.collection.name, [self.names["Ten"]])

		self.assertEqual({row["title"] for row in picks}, {"Nine", "Ten", "Hundred"})
		self.assertEqual(titles, {self.names["Ten"]: "Ten"})
