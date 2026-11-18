import { blockController, blockTemplates, lucideIcon, propertySections } from "builder";
import { computed, shallowRef, watch } from "vue";
import { collections, type Field } from "../collections";
import { getFieldsResource, getListEntriesResource, type Resource } from "../resources";
import CollectionListOptions from "./CollectionListOptions.vue";
import { DEFAULT_LIMIT, findEntryList, getDefaultOptions, makeEntryList } from "./entryLists";
import { registerTemplatePageItems } from "./templatePage";

/** The CMS group of the Block Templates panel, the right panel's Collection List options, and what a template page gets. */
export const registerEditorItems = () => {
	registerTemplatePageItems();

	// a new list shows the first collection, so it has entries at once. The right panel picks another
	const firstCollection = computed(() => collections.value[0]);
	const firstFields = shallowRef<Resource<Field[]> | null>(null);
	const firstEntries = shallowRef<Resource<Record<string, unknown>[]> | null>(null);
	watch(
		firstCollection,
		(row) => {
			firstFields.value = row ? getFieldsResource(row.name) : null;
			firstEntries.value = row
				? getListEntriesResource({ collection: row.name, limit: DEFAULT_LIMIT, filters: [] })
				: null;
			firstEntries.value?.reload();
		},
		{ immediate: true },
	);
	blockTemplates.register({
		name: "cms-collection-list",
		label: "Collection List",
		category: "CMS",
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
