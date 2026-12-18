# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import json
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import quote

import frappe
from builder.ai.agent import loop, pending
from builder.ai.agent.loop import AgentRunner
from builder.ai.agent.registry import build_default_registry

from builder_collections.agent import collection_tools, context, entry_tools
from builder_collections.agent.workspace import CollectionsWorkspace
from builder_collections.collections.registry import ENTRY_DOCTYPE, get_collection_doctype
from builder_collections.tests.fixtures import CollectionsTestCase, make_entry

CTX = SimpleNamespace()


def call_as_bob(name: str, args: dict):
	"""Call a terminal tool as Bob's turn does. Returns what Bob gets, and the card request."""
	turn = SimpleNamespace(
		tools=build_default_registry(),
		tool_context=SimpleNamespace(unavailable_tools=set()),
		page_changes=None,
		skill_missing=lambda tool: None,
	)
	with patch.object(loop, "request_confirmation") as request:
		return AgentRunner.handle_terminal(turn, {"tool_name": name, "args": args}), request


class TestAgent(CollectionsTestCase):
	"""What Bob can do in the app."""

	def setUp(self):
		super().setUp()
		self.collection = self.make_collection([{"label": "Summary", "fieldtype": "Small Text"}])

	def test_bob_gets_the_collections_tools(self):
		names = build_default_registry().names()

		for name in (
			"collections_list",
			"collections_save_entry",
			"collections_create",
			"collections_delete_entries",
		):
			self.assertIn(name, names)
		self.assertEqual(build_default_registry().get("collections_save_entry").label[1], "Saved an entry")

	def test_every_turn_learns_to_use_the_collections_tools(self):
		self.assertIn("collections_list", CollectionsWorkspace.guide)

	def test_a_template_page_tells_bob_its_entry_and_fields(self):
		text = context.get_page_context(self.collection.template_page)

		self.assertIn(self.collection.label, text)
		self.assertIn("builder_collections.entry.<fieldname>", text)
		self.assertIn("summary (Small Text)", text)

	def test_other_pages_get_no_collections_context(self):
		frappe.set_user("Administrator")
		page = frappe.get_doc({"doctype": "Builder Page", "page_title": "Not A Template"}).insert()
		self.addCleanup(frappe.delete_doc, "Builder Page", page.name, force=True)

		self.assertIsNone(context.get_page_context(page.name))

	def test_the_open_collection_and_entry_are_told_in_words(self):
		text = CollectionsWorkspace.get_screen_text({"collection": self.collection.name, "entry": "first"})

		self.assertIn(f"{self.collection.label} ({self.collection.name}) open", text)
		self.assertIn("its entry first", text)

	def test_a_screen_with_no_such_collection_tells_nothing(self):
		self.assertEqual(CollectionsWorkspace.get_screen_text({"collection": "Collection Missing"}), "")

	def test_saving_creates_an_entry_with_a_slug_from_its_title_then_changes_it(self):
		created = json.loads(
			entry_tools.save_entry(
				CTX, {"collection": self.collection.name, "values": {"title": "Hello There", "summary": "Hi"}}
			)
		)

		self.assertEqual(created["slug"], "hello-there")
		self.assertEqual(created["url"], f"{self.collection.url}/hello-there")
		entry_tools.save_entry(
			CTX, {"collection": self.collection.name, "entry": created["name"], "values": {"published": 1}}
		)
		self.assertEqual(frappe.db.get_value(ENTRY_DOCTYPE, created["name"], "published"), 1)

	def test_saving_refuses_a_field_the_collection_does_not_have(self):
		with self.assertRaises(frappe.ValidationError):
			entry_tools.save_entry(
				CTX, {"collection": self.collection.name, "values": {"title": "X", "colour": "red"}}
			)

	def test_a_multi_reference_is_given_and_read_as_entry_names(self):
		tags = self.make_collection()
		tag = make_entry(tags.name, title="News", slug="news")
		posts = self.make_collection(
			[{"label": "Tags", "fieldtype": "Table MultiSelect", "options": tags.name}]
		)

		saved = json.loads(
			entry_tools.save_entry(
				CTX, {"collection": posts.name, "values": {"title": "Post", "tags": [tag]}}
			)
		)
		read = json.loads(entry_tools.get_entry(CTX, {"collection": posts.name, "entry": saved["name"]}))

		self.assertEqual(read["tags"], [tag])

	def test_listing_shows_drafts_newest_first(self):
		make_entry(self.collection.name, title="Older", slug="older", published=1)
		make_entry(self.collection.name, title="Draft", slug="draft")

		rows = json.loads(entry_tools.list_entries(CTX, {"collection": self.collection.name}))

		self.assertEqual([row["title"] for row in rows], ["Draft", "Older"])

	def test_bob_gets_the_dashboard_links_of_a_collection_and_its_entries(self):
		entry = make_entry(self.collection.name, title="Hello", slug="hello")
		dashboard_url = f"/builder/dashboard/collections/{quote(self.collection.name, safe='')}"

		described = json.loads(collection_tools.get_collection(CTX, {"collection": self.collection.name}))
		[row] = json.loads(entry_tools.list_entries(CTX, {"collection": self.collection.name}))
		read = json.loads(entry_tools.get_entry(CTX, {"collection": self.collection.name, "entry": entry}))

		template_page_url = f"/builder/page/{quote(self.collection.template_page, safe='')}?slug=hello"
		self.assertEqual(described["dashboard_url"], dashboard_url)
		self.assertEqual(row["edit_url"], f"{dashboard_url}/entries/{entry}")
		self.assertEqual(row["template_page_url"], template_page_url)
		self.assertEqual((read["edit_url"], read["template_page_url"]), (row["edit_url"], template_page_url))

	def test_a_field_type_collections_lack_is_declined(self):
		result = collection_tools.create_collection(
			CTX, {"label": "Recipes", "fields": [{"label": "Cost", "fieldtype": "Currency"}]}
		)

		self.assertTrue(result.startswith("DECLINED"))

	def test_a_collection_is_created_without_asking(self):
		self.addCleanup(self.delete_collection, "Collection Agent Recipes")

		message = collection_tools.create_collection(
			CTX, {"label": "Agent Recipes", "fields": [{"label": "Cook Time", "fieldtype": "Int"}]}
		)

		self.assertEqual(get_collection_doctype("Collection Agent Recipes"), "Builder Collection")
		self.assertIn("Agent Recipes", message)

	def test_adding_a_field_runs_at_once_but_removing_one_asks(self):
		args = {"collection": self.collection.name, "add": [{"label": "Rating", "fieldtype": "Int"}]}
		added, not_asked = call_as_bob("collections_change_fields", args)
		removed, asked = call_as_bob(
			"collections_change_fields", {"collection": self.collection.name, "remove": ["rating"]}
		)

		self.assertIn("Changed the fields", added)
		not_asked.assert_not_called()
		self.assertIsNone(removed)
		self.assertIn("remove rating", asked.call_args.args[2])
		self.collection.reload()
		self.assertIn("rating", [field["fieldname"] for field in self.collection.fields])

	def test_deleting_entries_waits_for_the_user_then_deletes_them(self):
		entry = make_entry(self.collection.name, title="Gone", slug="gone")
		_, asked = call_as_bob(
			"collections_delete_entries",
			{"collection": self.collection.name, "entries": [entry, "no-such-entry"]},
		)

		# the card holds only the entries that exist, and Apply deletes those
		kind, payload = asked.call_args.args[1], asked.call_args.args[3]
		self.assertEqual(payload["entries"], [entry])
		self.assertTrue(frappe.db.exists(ENTRY_DOCTYPE, entry))
		pending.apply_pending_action(kind, payload)
		self.assertFalse(frappe.db.exists(ENTRY_DOCTYPE, entry))
