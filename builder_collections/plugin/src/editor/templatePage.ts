import { blockTemplates, insertBlock, lucideIcon, toolbarItems, usePageStore } from "builder";
import { watch } from "vue";
import { getFieldKind, useTemplateCollection, type Field } from "../collections";
import { getEntryBlock, getEntryFieldBlock, isShown } from "./entryBlocks";
import PreviewEntry from "./PreviewEntry.vue";

/** What a collection's template page gets in the editor: a first layout, its fields to drag, and the entry picker. */
export const registerTemplatePageItems = () => {
	// a drag sets its data in dragstart, so the fields load before a template is used
	const { collection, fields } = useTemplateCollection();
	blockTemplates.register({
		name: "collections-entry-details",
		label: "Entry Details",
		category: "Collections",
		icon: lucideIcon("lucide-file-text"),
		condition: () => Boolean(collection.value) && fields.value.length > 0,
		getBlock: () => getEntryBlock(fields.value),
	});
	toolbarItems.register({
		name: "collections-preview-entry",
		region: "right",
		before: "actions",
		component: PreviewEntry,
		props: () => ({ collection: collection.value }),
		condition: () => Boolean(collection.value),
	});
	registerFieldTemplates(fields);
	fillEmptyTemplatePage(() => collection.value?.template_page, fields);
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

/**
 * A template page that opens with no blocks gets Entry Details, so it shows the entry at once. Each page is
 * checked once per editor session, so a page the user empties on purpose stays empty.
 */
const fillEmptyTemplatePage = (getTemplatePage: () => string | undefined, fields: { value: Field[] }) => {
	const pageStore = usePageStore();
	const checkedPages = new Set<string>();
	// Builder clears settingPage once the page's blocks are on the canvas
	watch(
		() => [pageStore.settingPage, fields.value] as const,
		([settingPage, rows]) => {
			const page = pageStore.activePage?.name;
			if (settingPage || !rows.length || page !== getTemplatePage() || checkedPages.has(page)) return;
			checkedPages.add(page);
			if (!pageStore.pageBlocks[0]?.children.length) insertBlock(getEntryBlock(rows));
		},
		{ immediate: true },
	);
};
