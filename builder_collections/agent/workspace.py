"""Bob's workspace for the app, given through Builder's builder_agent_workspace hook. Its tools
and guide reach every turn, and it tells the Collections view's screen at the app's plugin homes."""

import frappe
from builder.ai.agent.workspace import AgentWorkspace

from builder_collections.agent.context import GUIDE, get_page_context
from builder_collections.agent.tools import get_tools
from builder_collections.collections import registry


class CollectionsWorkspace(AgentWorkspace):
	guide = GUIDE
	get_tools = staticmethod(get_tools)
	get_page_context = staticmethod(get_page_context)
	screen_keys = ("collection", "entry")

	@classmethod
	def get_screen_text(cls, values: dict) -> str:
		"""The collection and entry open in the Collections view. The panel only claims them, so the
		collection is read with the user's permissions, and a name that is not one is left out."""
		if not (name := values.get("collection")):
			return ""
		try:
			collection = registry.get_collection(name)
		except frappe.DoesNotExistError, frappe.PermissionError:
			return ""
		text = f"The user has the collection {collection.label} ({collection.name}) open in the Collections view."
		if entry := values.get("entry"):
			text += f" They are on its entry {entry}."
		return text
