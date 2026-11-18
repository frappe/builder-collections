<template>
	<CMSHeader :crumbs="[{ label: 'CMS', path: [] }, { label: 'Map a DocType' }]" :navigate="navigate">
		<Button variant="subtle" label="Cancel" @click="navigate([])" />
		<Button variant="solid" label="Map DocType" :loading="isSaving" :disabled="!canSave" @click="save" />
	</CMSHeader>

	<div class="no-scrollbar min-h-0 flex-1 overflow-auto">
		<div class="m-auto flex w-full max-w-xl flex-col gap-5 px-5 pb-24 pt-8">
			<div class="flex flex-col gap-1">
				<h1 class="text-xl-semibold text-ink-gray-9">Map a DocType</h1>
				<p class="text-p-sm text-ink-gray-5">
					Pages show the records of an existing DocType. The records stay where they are, and are
					edited in Desk.
				</p>
			</div>
			<Combobox
				v-model="doctype"
				label="DocType"
				placeholder="Pick a DocType"
				:options="(doctypesResource.data ?? []).map((name) => ({ label: name, value: name }))" />
			<template v-if="doctype">
				<FormControl v-model="label" label="Name" :placeholder="doctype" />
				<FormControl
					v-model="url"
					label="URL"
					:placeholder="`/${slugify(label || doctype)}`"
					:description="`Each record gets a page at ${url || `/${slugify(label || doctype)}`}/ and its slug.`" />
				<MultiSelect
					v-model="publicFields"
					label="Fields pages can show"
					placeholder="Pick fields"
					:options="fieldOptions" />
				<Combobox
					v-model="slugField"
					label="Slug field"
					description="Each record's address. It must be unique, so an address finds one record."
					:options="slugOptions" />
				<Combobox
					v-model="publishedField"
					label="Published field"
					placeholder="Add a Published checkbox"
					description="Pages show the records where it is checked. With none, the CMS adds one."
					:options="publishedOptions" />
			</template>
		</div>
	</div>
</template>

<script setup lang="ts">
import { Button, Combobox, FormControl, MultiSelect } from "frappe-ui";
import { computed, ref, shallowRef, watch } from "vue";
import CMSHeader from "./CMSHeader.vue";
import { cms, loadCollections, slugify, type Navigate } from "./collections";
import { showError } from "./errors";
import {
	getDoctypeFieldsResource,
	getMappableDoctypesResource,
	type DoctypeField,
	type Resource,
} from "./resources";
import { useSaveShortcut } from "./saveShortcut";

/** Makes a read-only collection of an existing DocType's records. */
const props = defineProps<{ navigate: Navigate }>();

const doctypesResource = getMappableDoctypesResource();
const doctype = ref<string | null>(null);
const label = ref("");
const url = ref("");
const publicFields = ref<string[]>([]);
const slugField = ref("name");
const publishedField = ref<string | null>(null);

// a resource is made in a watcher, as making one inside a computed changes what the computed reads
const fieldsResource = shallowRef<Resource<DoctypeField[]> | null>(null);
watch(doctype, (name) => (fieldsResource.value = name ? getDoctypeFieldsResource(name) : null));
const fields = computed(() => fieldsResource.value?.data ?? []);

const toOption = (field: DoctypeField) => ({ label: field.label || field.fieldname, value: field.fieldname });
const fieldOptions = computed(() => fields.value.map(toOption));
const slugOptions = computed(() => [
	{ label: "ID (name)", value: "name" },
	...fields.value.filter((field) => field.unique).map(toOption),
]);
const publishedOptions = computed(() =>
	fields.value.filter((field) => field.fieldtype === "Check").map(toOption),
);

// a new DocType starts fresh, with the choices that fit any DocType
watch(doctype, () => {
	publicFields.value = [];
	slugField.value = "name";
	publishedField.value = null;
});

const isSaving = ref(false);
const canSave = computed(() => Boolean(doctype.value && publicFields.value.length && slugField.value));

const save = async () => {
	isSaving.value = true;
	try {
		const collection = await cms("map_doctype", {
			doctype: doctype.value,
			fields: publicFields.value,
			slug_field: slugField.value,
			published_field: publishedField.value || null,
			label: label.value || null,
			url: url.value || null,
		});
		await loadCollections();
		props.navigate([collection.name]);
	} catch (error) {
		showError(error);
	} finally {
		isSaving.value = false;
	}
};
useSaveShortcut(save, () => canSave.value && !isSaving.value);
</script>
