import { STANDARD_FIELDS, type Collection, type Field } from "../collections";
import type { ListOptions } from "./entryLists";

/**
 * Builder gives each app's page data under the app's name. A template page reads its entry from
 * `builder_collections.entry`. Inside a list, a key names a field of the list's item.
 */
const bind = (key: string, type: "key" | "attribute", property: string) => ({
	key,
	comesFrom: "dataScript",
	type,
	property,
});

const TEXT_STYLES: Record<string, Record<string, string>> = {
	h1: { fontSize: "40px", fontWeight: "600", lineHeight: "1.2" },
	h3: { fontSize: "20px", fontWeight: "600", lineHeight: "1.3" },
	p: { fontSize: "16px", lineHeight: "1.6" },
	div: { fontSize: "16px", lineHeight: "1.6" },
};

const getText = (field: Field, element: string, key: string) => ({
	element,
	blockName: field.label,
	innerHTML: field.label,
	baseStyles: TEXT_STYLES[element],
	dynamicValues: [bind(key, "key", "innerHTML")],
});

const getImage = (field: Field, key: string) => ({
	element: "img",
	blockName: field.label,
	attributes: { alt: "" },
	baseStyles: {
		width: "100%",
		height: "auto",
		objectFit: "cover",
		borderRadius: "8px",
	},
	dynamicValues: [bind(key, "attribute", "src")],
});

/** A reference holds entry names only, and a page reads the target collection for its details, so references and flags get no block. */
export const isShown = (field: Field) =>
	["Attach Image", "Text Editor", "Data", "Small Text", "Date", "Int"].includes(field.fieldtype) &&
	field.fieldname !== "slug";

const getFieldBlock = (field: Field, key: string, titleElement: string) => {
	if (field.fieldname === "title") return getText(field, titleElement, key);
	if (field.fieldtype === "Attach Image") return getImage(field, key);
	// rich text is HTML, which the editor draws only in Builder's HTML block
	if (field.fieldtype === "Text Editor")
		return { ...getText(field, "div", key), originalElement: "__raw_html__" };
	return getText(field, "p", key);
};

/** A block bound to one field of a template page's entry. */
/**
 * Builder shows a block's own text when its field is empty, and here that text is the field's label.
 * So the block shows only when the field has a value. Builder checks this on the site and in previews,
 * and the canvas still shows the block to design it. A number of 0 would hide, so numbers always show
 */
const showWhenSet = (block: Record<string, unknown>, field: Field, key: string) =>
	field.fieldtype === "Int" ? block : { ...block, visibilityCondition: { key, comesFrom: "dataScript" } };

export const getEntryFieldBlock = (field: Field) => {
	const key = `builder_collections.entry.${field.fieldname}`;
	return showWhenSet(getFieldBlock(field, key, "h1"), field, key);
};

/** One block for each field a page can show, in field order. collections/template_page.py makes the same block
 * for a new template page, so change both. */
export const getEntryBlock = (fields: Field[]) => ({
	element: "div",
	blockName: "Entry Details",
	baseStyles: {
		display: "flex",
		flexDirection: "column",
		gap: "24px",
		width: "100%",
		maxWidth: "768px",
		padding: "64px 24px",
	},
	children: fields.filter(isShown).map(getEntryFieldBlock),
});

/** What a new list shows: the first image, the title, and the first short text. */
export const getDefaultFields = (fields: Field[]) =>
	[
		fields.find((field) => field.fieldtype === "Attach Image"),
		fields.find((field) => field.fieldname === "title"),
		fields.find(
			(field) =>
				["Data", "Small Text"].includes(field.fieldtype) && !STANDARD_FIELDS.includes(field.fieldname),
		),
	]
		.filter((field) => field !== undefined)
		.map((field) => field.fieldname);

/** A card that links to the entry's page, with the picked fields. */
const getEntryCard = (columns: Field[]) => ({
	element: "a",
	blockName: "Entry",
	attributes: { href: "#" },
	baseStyles: {
		display: "flex",
		flexDirection: "column",
		gap: "12px",
		color: "inherit",
		textDecoration: "none",
	},
	dynamicValues: [bind("url", "attribute", "href")],
	children: columns.map((field) =>
		showWhenSet(getFieldBlock(field, field.fieldname, "h3"), field, field.fieldname),
	),
});

const LIST_SIZE = { width: "100%", maxWidth: "1152px", padding: "64px 24px" };

const getGrid = (columns: Field[], dataKey: object) => ({
	element: "div",
	isRepeaterBlock: true,
	dataKey,
	baseStyles: {
		display: "grid",
		gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
		gap: "32px",
		...LIST_SIZE,
	},
	tabletStyles: { gridTemplateColumns: "repeat(2, minmax(0, 1fr))" },
	mobileStyles: { gridTemplateColumns: "minmax(0, 1fr)" },
	children: [getEntryCard(columns)],
});

const getRowStyles = (columns: Field[]) => ({
	display: "grid",
	gridTemplateColumns: `repeat(${columns.length}, minmax(0, 1fr))`,
	gap: "16px",
	padding: "12px 0",
	borderBottom: "1px solid #e5e7eb",
});

/** A header row, then a row for each entry that links to its page. On a phone each row stacks its fields. */
const getTable = (columns: Field[], dataKey: object) => {
	const header = {
		element: "div",
		blockName: "Header",
		baseStyles: { ...getRowStyles(columns), fontSize: "14px", fontWeight: "600" },
		mobileStyles: { display: "none" },
		children: columns.map((field) => ({ element: "p", blockName: field.label, innerHTML: field.label })),
	};
	const row = {
		element: "a",
		blockName: "Entry",
		attributes: { href: "#" },
		baseStyles: { ...getRowStyles(columns), color: "inherit", textDecoration: "none" },
		mobileStyles: { gridTemplateColumns: "minmax(0, 1fr)", gap: "4px" },
		dynamicValues: [bind("url", "attribute", "href")],
		// a hidden cell would move the next ones into its column, so an empty cell stays, blank
		children: columns.map((field) => ({ ...getFieldBlock(field, field.fieldname, "p"), innerHTML: "" })),
	};
	return {
		element: "div",
		baseStyles: { display: "flex", flexDirection: "column", ...LIST_SIZE },
		children: [
			header,
			{ element: "div", blockName: "Rows", isRepeaterBlock: true, dataKey, children: [row] },
		],
	};
};

/** A Collection List. Its repeater keeps the list's options beside its data key, where the server reads them. */
export const getEntryListBlock = (
	collection: Collection,
	fields: Field[],
	key: string,
	options: ListOptions,
) => {
	const dataKey = { key, comesFrom: "dataScript", builder_collections: options };
	const isTable = options.layout === "table";
	const columns = fields.filter((field) => options.fields.includes(field.fieldname));
	const block = isTable ? getTable(columns, dataKey) : getGrid(columns, dataKey);
	return { ...block, blockName: `${collection.label} ${isTable ? "Table" : "List"}` };
};
