"""The access roles now import too, as an import only makes entries. Sites made before need the rows."""

from builder_collections.collections.access import sync_all_collections


def execute():
	sync_all_collections()
