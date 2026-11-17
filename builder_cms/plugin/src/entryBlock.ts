import type { Field } from "./collections";

/** Builder gives each app's page data under the app's name. The CMS puts the page's entry in `entry`. */
const bind = (fieldname: string, type: "key" | "attribute", property: string) => ({
	key: `builder_cms.entry.${fieldname}`,
	comesFrom: "dataScript",
	type,
	property,
});

const TEXT_STYLES: Record<string, Record<string, string>> = {
	h1: { fontSize: "40px", fontWeight: "600", lineHeight: "1.2" },
	p: { fontSize: "16px", lineHeight: "1.6" },
	div: { fontSize: "16px", lineHeight: "1.6" },
};

const getText = (field: Field, element: string) => ({
	element,
	blockName: field.label,
	innerHTML: field.label,
	baseStyles: TEXT_STYLES[element],
	dynamicValues: [bind(field.fieldname, "key", "innerHTML")],
});

const getImage = (field: Field) => ({
	element: "img",
	blockName: field.label,
	attributes: { alt: "" },
	baseStyles: {
		width: "100%",
		height: "auto",
		objectFit: "cover",
		borderRadius: "8px",
	},
	dynamicValues: [bind(field.fieldname, "attribute", "src")],
});

/**
 * One block for each field a page can show, in field order. A reference holds entry names only, and a page
 * reads the target collection for its details, so references and flags get no block here.
 */
const getFieldBlock = (field: Field) => {
	if (field.fieldname === "title") return getText(field, "h1");
	if (field.fieldtype === "Attach Image") return getImage(field);
	if (field.fieldtype === "Text Editor") return getText(field, "div");
	if (["Data", "Small Text", "Date", "Int"].includes(field.fieldtype) && field.fieldname !== "slug") {
		return getText(field, "p");
	}
	return null;
};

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
	children: fields.map(getFieldBlock).filter((block) => block !== null),
});
