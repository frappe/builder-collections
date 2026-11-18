import { blockController, blockTemplates, lucideIcon, propertySections } from "builder";
import { computed } from "vue";
import { collections } from "../collections";
import { getFieldsResource, getListEntriesResource, useResourceFor } from "../resources";
import CollectionListOptions from "./CollectionListOptions.vue";
import { DEFAULT_LIMIT, findEntryList, getDefaultOptions, makeEntryList } from "./entryLists";
import { registerTemplatePageItems } from "./templatePage";

/** The Collections group of the Block Templates panel, the right panel's Collection List options, and what a template page gets. */
export const registerEditorItems = () => {
	registerTemplatePageItems();

	// a new list shows the first collection, so it has entries at once. The right panel picks another
	const firstCollection = computed(() => collections.value[0]);
	const firstName = () => firstCollection.value?.name;
	const firstFields = useResourceFor(firstName, getFieldsResource);
	const firstEntries = useResourceFor(firstName, (collection) => {
		const resource = getListEntriesResource({ collection, limit: DEFAULT_LIMIT, filters: [] });
		resource.reload();
		return resource;
	});
	blockTemplates.register({
		name: "collections-collection-list",
		label: "Collection List",
		category: "Collections",
		icon: lucideIcon("lucide-layout-grid"),
		condition: () => Boolean(firstFields.value?.data),
		getBlock: () =>
			makeEntryList(
				firstCollection.value,
				firstFields.value?.data ?? [],
				getDefaultOptions(firstCollection.value.name, firstFields.value?.data ?? []),
				firstEntries.value?.data ?? [],
			),
	});

	propertySections.register({
		name: "Collection List",
		before: "Collection",
		properties: [
			{
				component: CollectionListOptions,
				getProps: () => ({ list: findEntryList(blockController.getFirstSelectedBlock()) }),
				searchKeyWords: "Collection, List, Table, Grid, Items, Filters, Fields, CMS, Entries",
			},
		],
		condition: () => Boolean(findEntryList(blockController.getFirstSelectedBlock())),
	});
};
