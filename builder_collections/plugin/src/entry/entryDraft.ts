import { call } from "frappe-ui";
import { computed, ref, toRaw, watch } from "vue";
import { slugify, type Collection, type Field } from "../collections";
import { getEntryResource, getFieldsResource, onListUpdate } from "../resources";

/** An entry being edited: its fields, a copy to change, and its save. `entry` is a name, or "new". */
export const useEntryDraft = (collection: Collection, entry: string) => {
	const isNew = entry === "new";
	const fieldsResource = getFieldsResource(collection.name);
	const entryResource = isNew ? null : getEntryResource(collection.name, entry);
	const fields = computed<Field[]>(() => fieldsResource.data ?? []);
	const doc = ref<Record<string, any>>({});
	/** The entry as the server last gave it, so views of saved data skip the edits in progress. */
	const saved = ref<Record<string, any> | null>(null);
	/** Set by the first edit. Until then, a fresher copy from the server replaces the cached one. */
	const isEdited = ref(false);
	const isLoading = computed(() => !fields.value.length || Boolean(entryResource && !entryResource.data));
	const isSaving = ref(false);

	// a change from elsewhere replaces the form only until the first edit, as the watch below does
	onListUpdate(
		() => [collection.name],
		(names) => names.includes(entry) && entryResource?.reload(),
	);
	watch(
		() => entryResource?.data,
		(fresh) => {
			if (fresh) saved.value = fresh;
			if (fresh && !isEdited.value) doc.value = structuredClone(toRaw(fresh));
		},
		{ immediate: true },
	);

	/** A new entry's slug follows its title until the user types a slug of their own. */
	const setValue = (fieldname: string, value: unknown) => {
		const followsTitle = isNew && (doc.value.slug ?? "") === slugify(doc.value.title ?? "");
		isEdited.value = true;
		doc.value[fieldname] = value;
		if (fieldname === "title" && followsTitle) doc.value.slug = slugify(String(value ?? ""));
	};

	/** Saves and returns the saved entry. A failure is thrown to the caller. */
	const save = async () => {
		isSaving.value = true;
		try {
			const document = { ...doc.value, doctype: collection.name };
			const result: Record<string, any> = await call(isNew ? "frappe.client.insert" : "frappe.client.save", {
				doc: document,
			});
			doc.value = structuredClone(toRaw(result));
			saved.value = result;
			isEdited.value = false;
			return result;
		} finally {
			isSaving.value = false;
		}
	};

	return { isNew, fields, doc, saved, isLoading, isSaving, setValue, save };
};
