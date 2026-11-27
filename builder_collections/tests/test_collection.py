# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe

from builder_collections.builder_collections.doctype.builder_collection.builder_collection import (
	BuilderCollection,
)
from builder_collections.collections.registry import ENTRY_DOCTYPE, get_collection
from builder_collections.entries_api import get_entry_meta
from builder_collections.tests.fixtures import OUTSIDER, CollectionsTestCase, make_entry


class TestCollection(CollectionsTestCase):
	def test_a_collection_makes_field_rows_and_an_unpublished_template_page_but_no_doctype(self):
		collection = self.make_collection([{"label": "Body", "fieldtype": "Text Editor"}])

		fieldnames = collection.fieldnames
		page = frappe.get_doc("Builder Page", collection.template_page)
		self.assertEqual(fieldnames, ["title", "slug", "published", "body"])
		self.assertEqual([row.fieldname for row in collection.entry_fields], ["body"])
		self.assertEqual((collection.name, collection.is_mapped), (f"Collection {collection.label}", False))
		self.assertFalse(frappe.db.exists("DocType", collection.name))
		self.assertEqual(collection.url, "/" + collection.label.lower().replace(" ", "-"))
		self.assertEqual((page.route, page.published), (f"{collection.url.strip('/')}/:slug", 0))

	def test_a_new_template_page_shows_the_entry(self):
		fields = [
			{"label": "Body", "fieldtype": "Text Editor"},
			{"label": "Cover", "fieldtype": "Attach Image"},
			{"label": "Count", "fieldtype": "Int"},
		]
		page = frappe.get_doc("Builder Page", self.make_collection(fields).template_page)

		root = frappe.parse_json(page.draft_blocks)[0]
		details = root["children"][0]
		title, body, cover, count = details["children"]
		self.assertEqual((root["originalElement"], details["blockName"]), ("body", "Entry Details"))
		# slug and the published flag get no block
		self.assertEqual([child["blockName"] for child in details["children"]], ["Title", "Body", "Cover", "Count"])
		self.assertEqual(title["element"], "h1")
		self.assertEqual(title["dynamicValues"][0]["key"], "builder_collections.entry.title")
		self.assertEqual(title["visibilityCondition"]["key"], "builder_collections.entry.title")
		self.assertEqual(body["originalElement"], "__raw_html__")
		self.assertEqual((cover["element"], cover["dynamicValues"][0]["property"]), ("img", "src"))
		# a number of 0 would hide, so numbers always show
		self.assertNotIn("visibilityCondition", count)

	def test_a_list_shows_the_title_and_filters_by_title_and_references(self):
		target = self.make_collection()
		collection = self.make_collection([{"label": "Author", "fieldtype": "Link", "options": target.name}])

		[meta] = get_entry_meta(collection.name)["docs"]
		self.assertEqual(meta["title_field"], "title")
		self.assertEqual(
			[field["fieldname"] for field in meta["fields"] if field["in_list_view"]],
			["title", "slug", "published"],
		)
		self.assertEqual(
			[field["fieldname"] for field in meta["fields"] if field["in_standard_filter"]],
			["title", "author"],
		)
		# a list's reference filter searches the collection it links to
		self.assertEqual(meta["fields"][-1]["options"], target.name)

	def test_a_new_url_moves_the_template_page(self):
		collection = self.make_collection(url="Blog Posts")

		collection.url = "/news/"
		collection.save()

		self.assertEqual(collection.url, "/news")
		self.assertEqual(frappe.db.get_value("Builder Page", collection.template_page, "route"), "news/:slug")

	def test_the_template_page_keeps_its_route_and_stays(self):
		page = frappe.get_doc("Builder Page", self.make_collection().template_page)
		frappe.set_user("Administrator")

		page.route = "elsewhere/:slug"
		with self.assertRaises(frappe.ValidationError):
			page.save()
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("Builder Page", page.name)

	def test_deleting_a_collection_deletes_its_entries_and_page(self):
		collection = self.make_collection()
		entry = make_entry(collection.name, title="Gone", slug="gone")
		page = collection.template_page

		self.delete_collection(collection.name)

		self.assertFalse(frappe.db.exists(ENTRY_DOCTYPE, entry))
		self.assertFalse(frappe.db.exists("Builder Page", page))

	def test_deleting_a_collection_deletes_its_list_settings(self):
		collection = self.make_collection()
		settings = frappe.qb.Table("__UserSettings")
		frappe.qb.into(settings).insert(frappe.session.user, collection.name, "{}").run()

		self.delete_collection(collection.name)

		self.assertFalse(frappe.qb.from_(settings).select("*").where(settings.doctype == collection.name).run())

	def test_a_field_change_tells_open_views(self):
		collection = self.make_collection([])

		with patch("frappe.publish_realtime") as publish:
			collection.update_fields(add=[{"label": "Featured", "fieldtype": "Check"}])

		updates = [call.args[1] for call in publish.call_args_list if call.args[0] == "list_update"]
		self.assertIn(
			{"doctype": "Builder Collection", "name": collection.name},
			[{"doctype": update["doctype"], "name": update["name"]} for update in updates],
		)

	def test_fields_are_added_changed_and_removed(self):
		collection = self.make_collection([{"label": "Teaser", "fieldtype": "Small Text"}])

		collection.update_fields(
			add=[{"label": "Featured", "fieldtype": "Check"}],
			change=[{"fieldname": "teaser", "label": "Summary", "reqd": 1, "in_standard_filter": 1}],
		)
		entry = make_entry(collection.name, title="Hi", slug="hi", teaser="Short", featured=1)
		collection.update_fields(remove=["featured"])

		fields = {field["fieldname"]: field for field in collection.fields}
		self.assertEqual(
			(fields["teaser"]["label"], fields["teaser"]["reqd"], fields["teaser"]["in_standard_filter"]),
			("Summary", 1, 1),
		)
		self.assertNotIn("featured", fields)
		data = frappe.parse_json(frappe.db.get_value(ENTRY_DOCTYPE, entry, "data"))
		self.assertEqual(data, {"teaser": "Short"})

	def test_fields_are_reordered_with_new_ones_named_by_their_key(self):
		collection = self.make_collection(
			[{"label": "Teaser", "fieldtype": "Small Text"}, {"label": "Body", "fieldtype": "Text Editor"}]
		)

		collection.update_fields(
			add=[{"label": "Cover", "fieldtype": "Attach Image", "key": "new-1"}],
			order=["new-1", "body", "teaser"],
		)

		fieldnames = collection.fieldnames
		self.assertEqual(fieldnames, ["title", "slug", "published", "cover", "body", "teaser"])

	def test_a_type_change_and_a_standard_field_removal_are_refused(self):
		collection = self.make_collection([{"label": "Count", "fieldtype": "Int"}])

		with self.assertRaises(frappe.ValidationError):
			collection.update_fields(change=[{"fieldname": "count", "fieldtype": "Data"}])
		with self.assertRaises(frappe.ValidationError):
			collection.update_fields(remove=["slug"])

	def test_a_second_collection_with_the_same_label_is_refused(self):
		collection = self.make_collection()

		with self.assertRaises(frappe.ValidationError):
			BuilderCollection.create(collection.label)

	def test_an_outsider_cannot_create_or_read(self):
		collection = self.make_collection()
		frappe.set_user(OUTSIDER)

		with self.assertRaises(frappe.PermissionError):
			BuilderCollection.create("Outsider")
		with self.assertRaises(frappe.PermissionError):
			get_collection(collection.name)
