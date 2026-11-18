# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import json
from unittest.mock import patch

import frappe
from frappe.utils import set_request
from frappe.website.serve import get_response

from builder_collections.api import get_entry_preview_html, get_list_entries
from builder_collections.collections.entry_preview import PREVIEW_FLAG
from builder_collections.collections.page_data import get_page_data
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry


class TestPageData(CollectionsTestCase):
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

		self.assertEqual(data.builder_collections["entry"]["title"], "Live")

	def test_other_pages_get_nothing(self):
		frappe.set_user("Administrator")
		page = frappe.get_doc({"doctype": "Builder Page", "page_title": "Other"}).insert()
		self.addCleanup(frappe.delete_doc, "Builder Page", page.name, force=True)

		self.assertIsNone(get_page_data(page))

	def make_page(self, *lists: dict, draft: bool = False):
		frappe.set_user("Administrator")
		blocks = json.dumps([{"element": "div", "children": list(lists)}])
		page = frappe.get_doc(
			{"doctype": "Builder Page", "page_title": "Index", "draft_blocks" if draft else "blocks": blocks}
		).insert()
		self.addCleanup(frappe.delete_doc, "Builder Page", page.name, force=True)
		return page

	def make_list(self, key: str, **options) -> dict:
		options = {"collection": self.collection.name, **options}
		return {
			"isRepeaterBlock": True,
			"dataKey": {"key": f"builder_collections.lists.{key}", "builder_collections": options},
		}

	def test_each_list_gets_its_own_published_entries_with_their_urls(self):
		make_entry(self.collection.name, title="Second", slug="second", published=1)
		page = self.make_page(
			self.make_list("newest", limit=1),
			self.make_list("matching", filters=[["title", "like", "liv"]]),
		)

		lists = get_page_data(page)["lists"]

		self.assertEqual([entry["title"] for entry in lists["newest"]], ["Second"])
		self.assertEqual([entry["title"] for entry in lists["matching"]], ["Live"])
		self.assertEqual(lists["matching"][0]["url"], f"{self.collection.url}/live")

	def test_the_editor_reads_the_draft_and_shows_draft_entries(self):
		page = self.make_page(self.make_list("all"), draft=True)
		frappe.form_dict.method = "get_page_data"

		entries = get_page_data(page)["lists"]["all"]

		self.assertEqual({entry["title"] for entry in entries}, {"Live", "Draft"})

	def test_the_panel_gets_a_list_with_drafts_as_the_canvas_shows_it(self):
		frappe.set_user("Administrator")

		entries = get_list_entries(self.collection.name, limit=1, filters=[["title", "=", "Draft"]])

		self.assertEqual([entry["title"] for entry in entries], ["Draft"])

	def test_a_list_of_a_deleted_collection_is_empty(self):
		page = self.make_page(self.make_list("gone", collection="Collection No Such Collection"))

		self.assertEqual(get_page_data(page)["lists"]["gone"], [])

	def test_the_entry_form_preview_shows_values_before_save(self):
		frappe.set_user("Administrator")
		title = {
			"element": "h1",
			"dynamicValues": [
				{
					"key": "builder_collections.entry.title",
					"type": "key",
					"property": "innerHTML",
					"comesFrom": "dataScript",
				}
			],
		}
		frappe.db.set_value(
			"Builder Page",
			self.page.name,
			"draft_blocks",
			json.dumps([{"element": "div", "children": [title]}]),
		)
		frappe.clear_document_cache("Builder Page", self.page.name)
		self.addCleanup(frappe.flags.pop, PREVIEW_FLAG, None)
		# the render marks the request as a preview, so the next test gets the request it had
		self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
		set_request(method="POST", path="/")
		entry = {"title": "Not saved yet", "slug": "live"}
		# as the API gets them, so the render meets the request's own arguments
		frappe.form_dict.update(collection=self.collection.name, entry=entry)

		response = get_entry_preview_html(self.collection.name, entry)

		self.assertIn("Not saved yet", response.get_data(as_text=True))

	def test_the_entry_form_preview_of_an_empty_new_entry_renders(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.flags.pop, PREVIEW_FLAG, None)
		self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
		set_request(method="POST", path="/")
		frappe.form_dict.update(collection=self.collection.name, entry={})

		response = get_entry_preview_html(self.collection.name, {})

		self.assertEqual(response.status_code, 200)

	def test_no_field_takes_the_url_name(self):
		with self.assertRaises(frappe.ValidationError):
			self.make_collection([{"label": "URL", "fieldtype": "Data"}])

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
