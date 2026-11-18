<template>
	<!-- the right toolbar spaces items by 16px and Builder's own icons by 8px, so these join their group -->
	<div class="-mr-2 flex items-center gap-2">
		<Combobox
			:options="entryOptions"
			:modelValue="slug"
			placeholder="Search entries"
			@update:modelValue="pick">
			<template #trigger>
				<Button
					variant="ghost"
					:icon="lucideIcon('lucide-eye')"
					:aria-label="tooltip"
					:tooltip="tooltip" />
			</template>
		</Combobox>
		<Button
			v-if="entry"
			variant="ghost"
			:icon="lucideIcon('lucide-pencil')"
			:aria-label="editLabel"
			:tooltip="editLabel"
			@click="edit" />
		<EntryEditDialog
			v-if="isEditing && entry"
			v-model:open="isEditing"
			:collection="collection"
			:entry="entry.name"
			@saved="showSaved" />
	</div>
</template>

<script setup lang="ts">
import { lucideIcon, usePageStore } from "builder";
import { Button, Combobox } from "frappe-ui";
import { computed, ref, shallowRef, watch } from "vue";
import { getDeskUrl, isMapped, type Collection } from "../collections";
import { getListEntriesResource, type Resource } from "../resources";
import EntryEditDialog from "./EntryEditDialog.vue";

/** Picks the entry a template page shows in the editor, and edits it. Picking fills `:slug`, as Builder's URL Variables do. */
const props = defineProps<{ collection: Collection }>();
const pageStore = usePageStore();
const LIMIT = 200;

const entriesResource = shallowRef<Resource<Record<string, any>[]> | null>(null);
watch(
	() => props.collection.name,
	(collection) => {
		entriesResource.value = getListEntriesResource({ collection, limit: LIMIT, filters: [] });
		entriesResource.value.reload();
	},
	{ immediate: true },
);
const entries = computed(() => entriesResource.value?.data ?? []);
const entryOptions = computed(() =>
	entries.value.map((entry) => ({ label: entry.title || entry.slug, value: entry.slug })),
);

const slug = computed(() => pageStore.routeVariables.slug || null);
const pick = (value: string | null) => value && pageStore.setRouteVariable("slug", value);

// a page with no entry picked, or whose entry is gone, shows the newest. A slug older than the
// newest LIMIT entries is not in the list, so it is only replaced when the list holds every entry
watch(
	entries,
	(rows) => {
		const isGone = rows.length < LIMIT && !rows.some((row) => row.slug === slug.value);
		if (rows.length > 0 && (!slug.value || isGone)) pick(rows[0].slug);
	},
	{ immediate: true },
);
const title = computed(() => entryOptions.value.find((option) => option.value === slug.value)?.label);
const tooltip = computed(() =>
	title.value ? `Preview entry: ${title.value}` : `No ${props.collection.label} entries yet`,
);

const entry = computed(() => entries.value.find((row) => row.slug === slug.value));
const isEditing = ref(false);
// a mapped collection's entries are edited in Desk, as in the dashboard
const editLabel = computed(() => (isMapped(props.collection) ? "Edit entry in Desk" : "Edit entry"));
const edit = () => {
	if (isMapped(props.collection))
		window.open(getDeskUrl(props.collection.name, entry.value?.name), "_blank");
	else isEditing.value = true;
};

/** The canvas and this list show the saved values. A new slug moves the preview with it. */
const showSaved = (saved: Record<string, any>) => {
	entriesResource.value?.reload();
	if (saved.slug !== slug.value) pick(saved.slug);
	else pageStore.setPageData(pageStore.activePage);
};
</script>
