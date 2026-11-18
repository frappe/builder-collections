import { computed, ref, watch } from "vue";
import { isReference, STANDARD_FIELDS, type Collection, type Field } from "../collections";
import { callMethod, getFieldsResource } from "../resources";

/** A field on the settings page. `fieldname` is set once the field is saved; until then it is new. */
export type DraftField = {
	key: string;
	label: string;
	fieldtype: string;
	reqd: boolean;
	isQuickFilter: boolean;
	/** the collection a reference links to */
	linksTo?: string;
	fieldname?: string;
	isStandard?: boolean;
	saved?: { label: string; reqd: boolean; isQuickFilter: boolean };
};

/** A new collection starts with these. The page shows them locked on top, as every owned collection has them. */
const NEW_COLLECTION_FIELDS: Field[] = [
	{ fieldname: "title", label: "Title", fieldtype: "Data", reqd: 1 },
	{ fieldname: "slug", label: "Slug", fieldtype: "Data", reqd: 1 },
];

let nextKey = 0;

const toDraft = (field: Field): DraftField => ({
	key: field.fieldname,
	label: field.label,
	fieldtype: field.fieldtype,
	reqd: Boolean(field.reqd),
	isQuickFilter: Boolean(field.in_standard_filter),
	linksTo: field.links_to,
	fieldname: field.fieldname,
	isStandard: STANDARD_FIELDS.includes(field.fieldname),
	saved: { label: field.label, reqd: Boolean(field.reqd), isQuickFilter: Boolean(field.in_standard_filter) },
});

/** The field as the entry editor gets it, so the preview shows a new field before it is saved. */
export const toField = (field: DraftField): Field => ({
	fieldname: field.fieldname ?? field.key,
	label: field.label || "Untitled",
	fieldtype: field.fieldtype,
	reqd: field.reqd ? 1 : 0,
	links_to: field.linksTo,
});

/**
 * The edits on the collection settings page, kept until Save. A new collection is made with its fields in one
 * call. An existing one sends only what changed: its label and address, then the added, changed and removed fields.
 */
export const useCollectionDraft = (collection?: Collection) => {
	const label = ref(collection?.label ?? "");
	const url = ref(collection?.url ?? "");
	const fields = ref<DraftField[]>(collection ? [] : NEW_COLLECTION_FIELDS.map(toDraft));
	const removed = ref<string[]>([]);
	/** The saved order of the fields after the standard ones */
	const savedOrder = ref<string[]>([]);

	/** The cached fields show at once. A fresher answer replaces them while nothing is changed yet. */
	const load = () => {
		if (!collection) return;
		const resource = getFieldsResource(collection.name);
		watch(
			() => resource.data,
			(saved) => {
				if (saved && !hasFieldChanges.value) {
					fields.value = saved.filter((field) => field.fieldname !== "published").map(toDraft);
					savedOrder.value = order.value;
				}
			},
			{ immediate: true },
		);
	};

	/** A reference is a quick filter by default, as the server makes it. */
	const addField = (fieldtype: string, index = fields.value.length) => {
		const key = `new-${nextKey++}`;
		const isQuickFilter = fieldtype === "Link";
		fields.value.splice(index, 0, { key, label: "", fieldtype, reqd: false, isQuickFilter });
		return key;
	};

	const removeField = (key: string) => {
		const field = fields.value.find((row) => row.key === key);
		if (field?.fieldname) removed.value.push(field.fieldname);
		fields.value = fields.value.filter((row) => row.key !== key);
	};

	const added = computed(() =>
		fields.value
			.filter((field) => !field.fieldname)
			.map((field) => ({
				key: field.key,
				label: field.label,
				fieldtype: field.fieldtype,
				reqd: Number(field.reqd),
				in_standard_filter: Number(field.isQuickFilter),
				...(isReference(field.fieldtype) ? { options: field.linksTo } : {}),
			})),
	);

	const changed = computed(() =>
		fields.value
			.filter(
				(field) =>
					field.saved &&
					(field.label !== field.saved.label ||
						field.reqd !== field.saved.reqd ||
						field.isQuickFilter !== field.saved.isQuickFilter),
			)
			.map((field) => ({
				fieldname: field.fieldname,
				label: field.label,
				reqd: Number(field.reqd),
				in_standard_filter: Number(field.isQuickFilter),
			})),
	);

	/** Saved fields by fieldname and new ones by key, as the server takes an order */
	const order = computed(() =>
		fields.value.filter((field) => !field.isStandard).map((field) => field.fieldname ?? field.key),
	);
	const isReordered = computed(() => order.value.join() !== savedOrder.value.join());

	const hasFieldChanges = computed(() =>
		Boolean(added.value.length + changed.value.length + removed.value.length || isReordered.value),
	);
	const isDirty = computed(
		() =>
			!collection ||
			label.value !== collection.label ||
			url.value !== collection.url ||
			hasFieldChanges.value,
	);

	const save = async (): Promise<string> => {
		if (!collection) {
			const created = await callMethod("create_collection", {
				label: label.value,
				url: url.value || null,
				fields: added.value,
			});
			return created.name;
		}
		if (label.value !== collection.label || url.value !== collection.url) {
			await callMethod("update_collection", { collection: collection.name, label: label.value, url: url.value });
		}
		if (hasFieldChanges.value) {
			await callMethod("update_fields", {
				collection: collection.name,
				add: added.value,
				change: changed.value,
				remove: removed.value,
				order: order.value,
			});
		}
		return collection.name;
	};

	return { label, url, fields, load, addField, removeField, isDirty, save };
};
