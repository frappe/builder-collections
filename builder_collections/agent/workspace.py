"""Bob's workspace for the app, given through Builder's builder_agent_workspace hook. Its tools
and guide reach every turn, and it is the open workspace at the app's plugin homes."""

import frappe
from builder.ai.agent.context import ContextProvider
from builder.ai.agent.page.workspace import PageWorkspace

from builder_collections.agent.context import get_guide
from builder_collections.agent.tools import get_tools
from builder_collections.collections import registry


class CollectionScreen(ContextProvider):
	"""The collection and entry open in the Collections view. The panel only claims them, so the
	collection is read with the user's permissions, and a name that is not one is left out."""

	def __init__(self, collection: str | None, entry: str | None):
		self.collection = collection
		self.entry = entry

	def text(self, turn) -> str:
		if not self.collection:
			return ""
		try:
			collection = registry.get_collection(self.collection)
		except (frappe.DoesNotExistError, frappe.PermissionError):
			return ""
		text = f"The user has the collection {collection.label} ({collection.name}) open in the Collections view."
		if self.entry:
			text += f" They are on its entry {self.entry}."
		return text


class CollectionsWorkspace(PageWorkspace):
	get_tools = staticmethod(get_tools)
	get_guide = staticmethod(get_guide)
	explained_screen = (*PageWorkspace.explained_screen, "collection", "entry")

	@property
	def context_providers(self) -> tuple:
		screen = CollectionScreen(self.screen_context.get("collection"), self.screen_context.get("entry"))
		return (screen, *super().context_providers)
