# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_cms.tests.fixtures import CMSTestCase

API = "builder_cms.api"


class TestAPI(CMSTestCase):
	def test_a_collection_and_its_entries_through_the_api(self):
		label = f"Test {frappe.generate_hash(length=6)}"
		collection = frappe.call(
			f"{API}.create_collection", label=label, fields=[{"label": "Body", "fieldtype": "Data"}]
		)
		self.addCleanup(self.delete_collection, collection["name"])

		entry = frappe.call(
			f"{API}.save_entry", collection=collection["name"], entry={"title": "One", "body": "x"}
		)
		rows = frappe.call(f"{API}.query_entries", collection=collection["name"], fields=["body"])
		updated = frappe.call(f"{API}.update_collection", collection=collection["name"], url="/notes")
		frappe.call(f"{API}.delete_entry", collection=collection["name"], name=entry["name"])

		self.assertEqual([row["body"] for row in rows], ["x"])
		self.assertEqual(collection["doctype"], "CMS Collection")
		listed = [row for row in frappe.call(f"{API}.get_collections") if row["name"] == collection["name"]]
		self.assertEqual(set(listed[0]), {"name", "label", "url", "template_page", "doctype"})
		fields = frappe.call(f"{API}.get_fields", collection=collection["name"])
		self.assertEqual([field["fieldname"] for field in fields], ["title", "slug", "published", "body"])
		self.assertEqual(updated["url"], "/notes")
		self.assertEqual(frappe.call(f"{API}.query_entries", collection=collection["name"]), [])
		self.assertEqual(frappe.call(f"{API}.get_access")["can_create"], True)
