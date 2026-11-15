# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.utils import set_request
from frappe.website.serve import get_response

from builder_cms.collections.page_data import get_page_data
from builder_cms.tests.fixtures import CMSTestCase, make_entry


class TestPageData(CMSTestCase):
	def setUp(self):
		super().setUp()
		self.collection = self.make_collection([{"label": "Body", "fieldtype": "Text Editor"}])
		make_entry(self.collection.name, title="Live", slug="live", body="Hi", published=1)
		make_entry(self.collection.name, title="Draft", slug="draft")
		self.page = frappe.get_doc("Builder Page", self.collection.template_page)
		self.addCleanup(frappe.form_dict.clear)

	def get_entry(self, slug: str | None = None) -> dict:
		frappe.form_dict.slug = slug
		return get_page_data(self.page)["entry"]

	def test_the_live_page_shows_a_published_entry_and_404s_a_draft(self):
		self.assertEqual(self.get_entry("live")["body"], "Hi")
		with self.assertRaises(frappe.PageDoesNotExistError):
			self.get_entry("draft")

	def test_the_editor_canvas_shows_drafts_and_the_newest_entry_without_a_slug(self):
		frappe.form_dict.method = "get_page_data"

		self.assertEqual(self.get_entry("draft")["title"], "Draft")
		self.assertEqual(self.get_entry()["title"], "Draft")

	def test_the_preview_shows_a_draft(self):
		with patch.object(frappe.local, "request", frappe._dict(for_preview=True), create=True):
			self.assertEqual(self.get_entry("draft")["title"], "Draft")

	def test_builder_gives_the_entry_under_the_app_name(self):
		data = self.page.get_page_data(route_variables={"slug": "live"})

		self.assertEqual(data.builder_cms["entry"]["title"], "Live")

	def test_other_pages_get_nothing(self):
		frappe.set_user("Administrator")
		page = frappe.get_doc({"doctype": "Builder Page", "page_title": "Other"}).insert()
		self.addCleanup(frappe.delete_doc, "Builder Page", page.name, force=True)

		self.assertIsNone(get_page_data(page))

	def test_a_missing_entry_answers_404_on_the_site(self):
		frappe.set_user("Administrator")
		self.page.flags.changed_by_collection = True
		self.page.publish()
		frappe.set_user("Guest")

		response = get_response(f"{self.collection.url}/no-such-entry")

		self.assertEqual(response.status_code, 404)

	def test_a_404_is_not_remembered_so_a_later_entry_shows(self):
		frappe.set_user("Administrator")
		self.page.flags.changed_by_collection = True
		self.page.publish()
		frappe.cache.delete_value("website_404")
		frappe.set_user("Guest")

		with patch.dict(frappe.conf, {"developer_mode": 0, "disable_website_cache": 0}):
			set_request(method="GET", path=f"{self.collection.url}/later")
			self.assertEqual(get_response().status_code, 404)

		self.assertFalse(frappe.cache.hgetall("website_404"))
