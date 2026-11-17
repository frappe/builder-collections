import { usePageStore } from "builder";
import { call } from "frappe-ui";
import { computed, shallowRef, watch } from "vue";
import { collectionsResource, getFieldsResource, type Resource } from "./resources";

const API = "builder_cms.api";

export type Collection = {
	name: string;
	label: string;
	url: string;
	template_page: string;
	/** "CMS Collection" when the CMS owns the entries, "CMS Mapped Collection" when another DocType holds them */
	doctype: string;
};

export type Field = {
	fieldname: string;
	label: string;
	fieldtype: string;
	reqd: 0 | 1;
	options?: string;
	/** shown as a quick filter above the entries list */
	in_standard_filter?: 0 | 1;
	/** the collection a reference field links to */
	links_to?: string;
};

/** Builder's dashboard navigation: it goes to /dashboard/cms/<path>. */
export type Navigate = (path: string[], options?: { replace?: boolean }) => void;

/** The field types a collection can add, in the words the CMS shows, in the order the type picker shows them. */
export const FIELD_KINDS = [
	{ fieldtype: "Data", label: "Plain text", icon: "lucide-type", description: "One line, such as a name" },
	{
		fieldtype: "Small Text",
		label: "Long text",
		icon: "lucide-align-left",
		description: "Several lines of plain text",
	},
	{
		fieldtype: "Text Editor",
		label: "Rich text",
		icon: "lucide-pilcrow",
		description: "Text with headings, lists and links",
	},
	{
		fieldtype: "Attach Image",
		label: "Image",
		icon: "lucide-image",
		description: "A picture, by its file address",
	},
	{ fieldtype: "Date", label: "Date", icon: "lucide-calendar", description: "A day on the calendar" },
	{ fieldtype: "Int", label: "Number", icon: "lucide-hash", description: "A whole number" },
	{
		fieldtype: "Check",
		label: "Switch",
		icon: "lucide-toggle-left",
		description: "On or off, such as Featured",
	},
	{
		fieldtype: "Link",
		label: "Reference",
		icon: "lucide-link",
		description: "One entry of another collection",
	},
	{
		fieldtype: "Table MultiSelect",
		label: "Multi-reference",
		icon: "lucide-layers",
		description: "Several entries of another collection",
	},
];

export const getFieldKind = (fieldtype: string) =>
	FIELD_KINDS.find((kind) => kind.fieldtype === fieldtype) ?? {
		fieldtype,
		label: fieldtype,
		icon: "lucide-box",
		description: "",
	};

export const isReference = (fieldtype: string) => ["Link", "Table MultiSelect"].includes(fieldtype);

/** The fields every owned collection has. They cannot change or go. */
export const STANDARD_FIELDS = ["title", "slug", "published"];

export const cms = (method: string, params?: Record<string, unknown>) => call(`${API}.${method}`, params);

export const collections = computed<Collection[]>(() => collectionsResource.data ?? []);

export const loadCollections = () => collectionsResource.reload();

export const isMapped = (collection: Collection) => collection.doctype === "CMS Mapped Collection";

export const slugify = (text: string) =>
	text
		.toLowerCase()
		.replace(/[^a-z0-9]+/g, "-")
		.replace(/^-|-$/g, "");

/** The Desk address of a mapped entry. Mapped entries are edited there. */
export const getDeskUrl = (doctype: string, name = "") => `/app/${slugify(doctype)}/${name}`;

/** The collection whose template page is open in the editor, with its fields, for the entry details template. */
export const useTemplateCollection = () => {
	const pageStore = usePageStore();
	const collection = computed(() =>
		collections.value.find((row) => row.template_page === pageStore.activePage?.name),
	);
	// a resource per collection, asked for once each time the collection changes
	const fieldsResource = shallowRef<Resource<Field[]> | null>(null);
	watch(collection, (current) => (fieldsResource.value = current ? getFieldsResource(current.name) : null), {
		immediate: true,
	});
	const fields = computed(() => fieldsResource.value?.data ?? []);
	return { collection, fields };
};
