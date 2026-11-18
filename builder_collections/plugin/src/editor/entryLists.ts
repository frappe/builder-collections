import { Block, usePageStore } from "builder";
import type { Collection, Field } from "../collections";
import type { Condition } from "../list/filters";
import { getDefaultFields, getEntryListBlock } from "./entryBlocks";

/** What a Collection List shows, and how. */
export type ListOptions = {
	collection: string;
	layout: "grid" | "table";
	limit: number;
	filters: Condition[];
	/** the fieldnames each entry shows, in the collection's field order */
	fields: string[];
};

const LIST_PREFIX = "builder_collections.lists.";

export const DEFAULT_LIMIT = 6;

export const getDefaultOptions = (collection: string, fields: Field[]): ListOptions => ({
	collection,
	layout: "grid",
	limit: DEFAULT_LIMIT,
	filters: [],
	fields: getDefaultFields(fields),
});

export const getListOptions = (list: Block): ListOptions => list.dataKey.builder_collections;

/** The repeater that keeps a list's options: the selected block, or the rows of a selected table. */
export const findEntryList = (block?: Block | null): Block | null | undefined =>
	[block, ...(block?.children ?? [])].find((item) => item?.dataKey?.builder_collections);

/** A new key each time the entries change, so a copy of the list with other options never shares them. */
const getNewKey = (collection: string) =>
	`${LIST_PREFIX}${collection.toLowerCase().replace(/\W+/g, "_")}_${Math.random().toString(36).slice(2, 8)}`;

/** The canvas shows the page data the server gave on load. A list changed since then gets its entries here. */
const showEntries = (key: string, entries: unknown[]) => {
	const pageStore = usePageStore();
	pageStore.pageData ??= {};
	const data = (pageStore.pageData.builder_collections ??= {});
	(data.lists ??= {})[key.slice(LIST_PREFIX.length)] = entries;
};

export const makeEntryList = (
	collection: Collection,
	fields: Field[],
	options: ListOptions,
	entries: unknown[],
) => {
	const key = getNewKey(collection.name);
	showEntries(key, entries);
	return getEntryListBlock(collection, fields, key, options);
};

/** Other entries in the same blocks, so the list keeps its styles. */
export const setListEntries = (list: Block, options: ListOptions, entries: unknown[]) => {
	const key = getNewKey(options.collection);
	showEntries(key, entries);
	list.dataKey = { ...list.dataKey, key, builder_collections: options };
};

/** Another collection or layout needs other blocks. They take the old list's place and its selection. */
export const replaceEntryList = (list: Block, block: Record<string, unknown>) => {
	const outer = getListOptions(list).layout === "table" ? list.getParentBlock() : list;
	const parent = outer.getParentBlock();
	parent.addChildAfter(block, outer).selectBlock();
	parent.removeChild(outer);
};

// addChild would put a new text block, such as the card's link, in edit mode, which selects it
const replaceChildren = (parent: Block, start: number, count: number, children: Record<string, unknown>[]) =>
	parent.children.splice(
		start,
		count,
		...children.map((child) => new Block({ ...child, parentBlock: parent })),
	);

/**
 * Other fields need another card, or another header and row. The list itself stays,
 * so its styles, the selection and the open field picker stay too.
 */
export const setListFields = (list: Block, block: Record<string, any>, options: ListOptions) => {
	const isTable = options.layout === "table";
	const [header, rows] = isTable ? block.children : [null, block];
	replaceChildren(list, 0, list.children.length, rows.children);
	const wrapper = list.getParentBlock();
	const headerIndex = wrapper.getChildIndex(list) - 1;
	if (isTable && headerIndex >= 0) replaceChildren(wrapper, headerIndex, 1, [header]);
	list.dataKey = { ...list.dataKey, builder_collections: options };
};
