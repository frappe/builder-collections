import { computed, ref, toRaw, watch } from "vue";
import { getEntryDoctype, slugify, type Collection, type Field } from "../collections";
import { callEntriesMethod, getEntryResource, getFieldsResource, onListUpdate } from "../resources";

/** An input gives "" for null, a boolean for 0 or 1, and text for a number. */
const toComparable = (value: unknown) => {
	if (typeof value === "boolean") return String(Number(value));
	return Array.isArray(value) ? JSON.stringify(value) : String(value ?? "");
};

/** An entry being edited: its fields, a copy to change, and its save. `entry` is a name, or "new". */
export const useEntryDraft = (collection: Collection, entry: string) => {
	const isNew = entry === "new";
	const fieldsResource = getFieldsResource(collection.name);
	const entryResource = isNew ? null : getEntryResource(collection.name, entry);
	const fields = computed<Field[]>(() => fieldsResource.data ?? []);
	const doc = ref<Record<string, any>>({});
	/** The entry as the server last gave it, so views of saved data skip the edits in progress. */
	const saved = ref<Record<string, any> | null>(null);
	/** The fields that differ from the saved entry. Without any, a fresher copy from the server replaces the form. */
	const editedFields = ref(new Set<string>());
	const isEdited = computed(() => editedFields.value.size > 0);
	const isLoading = computed(() => !fields.value.length || Boolean(entryResource && !entryResource.data));
	const isSaving = ref(false);

	// a change from elsewhere replaces the form only until the first edit, as the watch below does
	onListUpdate(
		() => [getEntryDoctype(collection)],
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
		doc.value[fieldname] = value;
		const isSaved = toComparable(value) === toComparable(saved.value?.[fieldname]);
		editedFields.value[isSaved ? "delete" : "add"](fieldname);
		if (fieldname === "title" && followsTitle) doc.value.slug = slugify(String(value ?? ""));
	};

	/** Saves and returns the saved entry. A failure is thrown to the caller. */
	const save = async () => {
		isSaving.value = true;
		try {
			const result: Record<string, any> = await callEntriesMethod("save_entry", {
				collection: collection.name,
				entry: doc.value,
			});
			doc.value = structuredClone(toRaw(result));
			saved.value = result;
			editedFields.value.clear();
			return result;
		} finally {
			isSaving.value = false;
		}
	};

	return { isNew, fields, doc, saved, isEdited, isLoading, isSaving, setValue, save };
};
