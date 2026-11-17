<template>
	<CMSHeader :crumbs="crumbs" :navigate="navigate">
		<Button
			v-if="tab === 'fields'"
			:label="isPreview ? 'Hide Preview' : 'Show Preview'"
			@click="isPreview = !isPreview" />
		<Button variant="subtle" label="Cancel" @click="close" />
		<Button
			v-if="!mapped"
			variant="solid"
			:label="collection ? 'Save' : 'Create Collection'"
			:loading="isSaving"
			:disabled="!canSave"
			@click="save" />
	</CMSHeader>

	<Tabs v-model="tab" class="flex min-h-0 flex-1 flex-col">
		<TabList class="px-5">
			<TabTrigger value="fields" label="Fields" />
			<TabTrigger value="settings" label="Settings" />
		</TabList>

		<TabPanel value="fields" class="flex min-h-0 flex-1 data-[state=inactive]:hidden">
			<EntryPreview v-if="isPreview" :label="label" :fields="previewFields" />
			<template v-else>
				<div class="min-w-0 flex-1 overflow-y-auto px-8 py-6">
					<div class="mx-auto flex max-w-xl flex-col gap-2">
						<p v-if="mapped" class="text-p-sm text-ink-gray-6">
							The records live in {{ collection?.name }}. Change its fields in Desk.
						</p>
						<FieldList
							v-model="fields"
							:selectedKey="openKey"
							:readOnly="mapped"
							@select="openField" />
						<Button
							v-if="!mapped"
							class="self-start"
							variant="subtle"
							:icon-left="lucideIcon('lucide-plus')"
							label="Add Field"
							@click="startField" />
					</div>
				</div>
				<div class="flex w-72 shrink-0 flex-col overflow-y-auto border-l border-outline-gray-1 p-4">
					<FieldSettings
						v-if="selectedField"
						:key="selectedField.key"
						:modelValue="selectedField"
						@close="closeField"
						@remove="removeOpenField" />
					<p v-else class="m-auto text-center text-p-sm text-ink-gray-5">
						Select a field to edit its properties.
					</p>
				</div>
			</template>
		</TabPanel>

		<TabPanel value="settings" class="min-h-0 flex-1 overflow-y-auto px-8 py-6 data-[state=inactive]:hidden">
			<div class="mx-auto flex max-w-xl flex-col gap-5">
				<FormControl v-model="label" label="Name" placeholder="Blog Posts" :disabled="mapped" />
				<FormControl
					v-model="url"
					label="Address"
					:placeholder="`/${slugify(label) || 'blog-posts'}`"
					:description="addressHint"
					:disabled="mapped" />
				<template v-if="collection">
					<hr class="w-full border-outline-gray-2" />
					<div class="flex flex-col items-start gap-2">
						<span class="text-md-semibold text-ink-gray-9">
							{{ mapped ? "Remove Collection" : "Delete Collection" }}
						</span>
						<p class="text-p-sm text-ink-gray-6">{{ deleteHint }}</p>
						<ConfirmButton
							:label="mapped ? 'Remove Collection' : 'Delete Collection'"
							icon="lucide-trash-2"
							:loading="isDeleting"
							@confirm="remove" />
					</div>
				</template>
			</div>
		</TabPanel>
	</Tabs>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, FormControl, TabList, TabPanel, Tabs, TabTrigger } from "frappe-ui";
import { computed, onMounted, ref } from "vue";
import CMSHeader from "./CMSHeader.vue";
import { toField, useCollectionDraft, type DraftField } from "./collectionDraft";
import {
	cms,
	isMapped,
	isReference,
	loadCollections,
	slugify,
	type Collection,
	type Navigate,
} from "./collections";
import ConfirmButton from "./ConfirmButton.vue";
import EntryPreview from "./EntryPreview.vue";
import { showError } from "./errors";
import FieldList from "./fields/FieldList.vue";
import FieldSettings from "./fields/FieldSettings.vue";

/** A new collection's page, or an existing one's settings. Nothing is saved until Save. */
const props = defineProps<{ collection?: Collection; navigate: Navigate }>();

const draft = useCollectionDraft(props.collection);
const { label, url, fields, addField, removeField, isDirty } = draft;
const mapped = computed(() => Boolean(props.collection && isMapped(props.collection)));
/** A new collection needs its name first. An existing one opens on its fields. */
const tab = ref(props.collection ? "fields" : "settings");
const isPreview = ref(false);
const openKey = ref("");
const selectedField = computed(() => fields.value.find((field) => field.key === openKey.value));
const previewFields = computed(() => fields.value.filter((field) => field.fieldtype).map(toField));
const isSaving = ref(false);
const isDeleting = ref(false);

const crumbs = computed(() =>
	props.collection
		? [
				{ label: "CMS", path: [] },
				{ label: props.collection.label, path: [props.collection.name] },
				{ label: "Settings" },
			]
		: [{ label: "CMS", path: [] }, { label: "New Collection" }],
);

/** Closing a new field that is still unfinished drops it, as its Discard does. */
const closeField = () => {
	if (selectedField.value && !selectedField.value.fieldname && !isFieldComplete(selectedField.value))
		removeField(openKey.value);
	openKey.value = "";
};

const openField = (key: string) => {
	if (key === openKey.value) return;
	closeField();
	openKey.value = key;
};

/** A new field opens at once, and the field that was open closes first. */
const startField = () => {
	closeField();
	openKey.value = addField();
};

const removeOpenField = () => {
	removeField(openKey.value);
	openKey.value = "";
};

const addressHint = computed(
	() =>
		`Each entry gets a page at ${url.value || `/${slugify(label.value) || "blog-posts"}`}/ and its slug.`,
);

const deleteHint = computed(() =>
	mapped.value
		? `This removes its template page. The records stay in ${props.collection?.name}.`
		: "This deletes every entry and the template page.",
);

const isFieldComplete = (field: DraftField) =>
	Boolean(field.fieldtype && field.label.trim()) &&
	(!isReference(field.fieldtype) || Boolean(field.linksTo));
const canSave = computed(
	() => Boolean(label.value.trim()) && isDirty.value && fields.value.every(isFieldComplete),
);

const close = () => props.navigate(props.collection ? [props.collection.name] : []);

const save = async () => {
	isSaving.value = true;
	try {
		const name = await draft.save();
		await loadCollections();
		props.navigate([name]);
	} catch (error) {
		showError(error);
	} finally {
		isSaving.value = false;
	}
};

const remove = async () => {
	isDeleting.value = true;
	try {
		await cms("delete_collection", { collection: props.collection?.name });
		await loadCollections();
		props.navigate([]);
	} catch (error) {
		showError(error);
	} finally {
		isDeleting.value = false;
	}
};

onMounted(draft.load);
</script>
