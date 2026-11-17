<template>
	<CMSHeader
		:crumbs="[
			{ label: 'CMS', path: [] },
			{ label: collection.label, path: [collection.name] },
			{ label: isNew ? 'New Entry' : doc.title || entry },
		]"
		:navigate="navigate">
		<ConfirmButton
			v-if="!isNew"
			label="Delete"
			icon="lucide-trash-2"
			:loading="isDeleting"
			@confirm="remove" />
		<Button variant="solid" label="Save" :loading="isSaving" :disabled="isLoading" @click="save" />
	</CMSHeader>

	<div v-if="isLoading" class="flex flex-1 items-center justify-center">
		<LoadingIndicator class="size-5 text-ink-gray-5" />
	</div>
	<div v-else class="no-scrollbar min-h-0 flex-1 overflow-auto">
		<div class="m-auto flex w-full max-w-2xl flex-col gap-5 px-5 pb-24 pt-8">
			<h1 class="truncate text-xl-semibold text-ink-gray-9">
				{{ isNew ? "New Entry" : doc.title || entry }}
			</h1>
			<FieldInput
				v-for="field in fields"
				:key="field.fieldname"
				:field="field"
				:modelValue="doc[field.fieldname]"
				@update:modelValue="(value) => setValue(field.fieldname, value)" />
		</div>
	</div>
</template>

<script setup lang="ts">
import { Button, call, LoadingIndicator, toast } from "frappe-ui";
import { computed, ref, toRaw, watch } from "vue";
import CMSHeader from "./CMSHeader.vue";
import ConfirmButton from "./ConfirmButton.vue";
import { slugify, type Collection, type Field, type Navigate } from "./collections";
import { showError } from "./errors";
import FieldInput from "./fields/FieldInput.vue";
import { getEntryResource, getFieldsResource } from "./resources";

/** `entry` is an entry's name, or "new". */
const props = defineProps<{ collection: Collection; entry: string; navigate: Navigate }>();

const isNew = computed(() => props.entry === "new");
const fieldsResource = getFieldsResource(props.collection.name);
const entryResource = isNew.value ? null : getEntryResource(props.collection.name, props.entry);
const fields = computed<Field[]>(() => fieldsResource.data ?? []);
const doc = ref<Record<string, any>>({});
/** Set by the first edit. Until then, a fresher copy from the server replaces the cached one. */
const isEdited = ref(false);
const isLoading = computed(() => !fields.value.length || Boolean(entryResource && !entryResource.data));

watch(
	() => entryResource?.data,
	(fresh) => {
		if (fresh && !isEdited.value) doc.value = structuredClone(toRaw(fresh));
	},
	{ immediate: true },
);
const isSaving = ref(false);
const isDeleting = ref(false);

/** A new entry's slug follows its title until the user types a slug of their own. */
const setValue = (fieldname: string, value: unknown) => {
	const followsTitle = isNew.value && (doc.value.slug ?? "") === slugify(doc.value.title ?? "");
	isEdited.value = true;
	doc.value[fieldname] = value;
	if (fieldname === "title" && followsTitle) doc.value.slug = slugify(String(value ?? ""));
};

const save = async () => {
	isSaving.value = true;
	try {
		const document = { ...doc.value, doctype: props.collection.name };
		const saved = await call(isNew.value ? "frappe.client.insert" : "frappe.client.save", {
			doc: document,
		});
		toast.success("Saved.");
		if (isNew.value) props.navigate([props.collection.name, "entries", saved.name], { replace: true });
		else {
			doc.value = saved;
			isEdited.value = false;
		}
	} catch (error) {
		showError(error);
	} finally {
		isSaving.value = false;
	}
};

const remove = async () => {
	isDeleting.value = true;
	try {
		await call("frappe.client.delete", { doctype: props.collection.name, name: props.entry });
		props.navigate([props.collection.name]);
	} catch (error) {
		showError(error);
	} finally {
		isDeleting.value = false;
	}
};
</script>
