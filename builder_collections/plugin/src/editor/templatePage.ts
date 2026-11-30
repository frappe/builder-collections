import { blockTemplates, leftPanelTabs, lucideIcon, useBuilderStore } from "builder";
import { watch } from "vue";
import { getFieldKind, useTemplateCollection, type Field } from "../collections";
import { getEntryBlock, getEntryFieldBlock, isShown } from "./entryBlocks";
import EntryPanel from "./EntryPanel.vue";
import { usePageEntry } from "./pageEntry";

const ENTRY_TAB = "collections-entry";

/** What a collection's template page gets in the editor: Entry Details and its fields to drag, and the Entry panel. */
export const registerTemplatePageItems = () => {
	// a drag sets its data in dragstart, so the fields load before a template is used
	const { collection, fields } = useTemplateCollection();
	const pageEntry = usePageEntry(collection);
	blockTemplates.register({
		name: "collections-entry-details",
		label: "Entry Details",
		category: "Collections",
		icon: lucideIcon("lucide-file-text"),
		condition: () => Boolean(collection.value) && fields.value.length > 0,
		getBlock: () => getEntryBlock(fields.value),
	});
	leftPanelTabs.register({
		name: ENTRY_TAB,
		label: "Entry",
		icon: lucideIcon("lucide-layers-2"),
		keepOpenOnSelection: true,
		minWidth: 300,
		lazy: true,
		component: EntryPanel,
		props: () => ({ collection: collection.value, pageEntry }),
		condition: () => Boolean(collection.value),
	});
	// the editor would show an empty panel for a tab that another page does not have
	const builderStore = useBuilderStore();
	watch(collection, (now) => {
		if (!now && builderStore.leftPanelActiveTab === ENTRY_TAB) builderStore.leftPanelActiveTab = "Layers";
	});
	registerFieldTemplates(fields);
};

/** One template per field, bound to the entry. Off a template page there are no fields, so none show. */
const registerFieldTemplates = (fields: { value: Field[] }) => {
	let unregisterAll: (() => void)[] = [];
	watch(
		() => fields.value,
		(rows) => {
			unregisterAll.forEach((unregister) => unregister());
			unregisterAll = rows.filter(isShown).map((field) =>
				blockTemplates.register({
					name: `collections-field-${field.fieldname}`,
					label: field.label,
					category: "Fields",
					icon: lucideIcon(getFieldKind(field.fieldtype).icon),
					getBlock: () => getEntryFieldBlock(field),
				}),
			);
		},
		{ immediate: true },
	);
};
