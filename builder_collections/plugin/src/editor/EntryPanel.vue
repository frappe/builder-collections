<template>
	<div class="flex h-full flex-col">
		<div class="flex h-7 shrink-0 items-center px-3 pt-2 text-sm font-medium text-ink-gray-7">Entry</div>
		<div class="flex shrink-0 flex-col gap-2 px-3 py-2">
			<Combobox
				class="w-full"
				:options="entryOptions"
				:modelValue="slug"
				:placeholder="entries.length ? 'Pick an entry' : `No ${collection.label} entries yet`"
				@update:modelValue="pick">
				<!-- the menu grows with its longest title, so a title takes the input's width, less the row's padding and check -->
				<template #item-label="{ item }">
					<div
						class="max-w-[calc(var(--reka-combobox-trigger-width)-3.5rem)] truncate leading-tighter"
						:title="item.label">
						{{ item.label }}
					</div>
				</template>
			</Combobox>
			<!-- a mapped collection's entries are edited in Desk, as in the dashboard -->
			<Button
				v-if="isMapped(collection) && entry"
				:icon-left="lucideIcon('lucide-external-link')"
				label="Edit in Desk"
				@click="openInDesk(entry.name)" />
			<p v-if="isElsewhere" class="text-p-xs text-ink-amber-6">
				You are editing {{ shown?.title || shown?.slug }}. The page shows another entry.
			</p>
		</div>
		<EntryPanelForm
			v-if="shown && !isMapped(collection)"
			:key="`${collection.name}/${shown.name}`"
			ref="form"
			:collection="collection"
			:entry="shown.name"
			@saved="showSaved" />
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { confirm } from "builder/internal/utils/helpers";
import { Button, Combobox } from "frappe-ui";
import { computed, getCurrentInstance, onUnmounted, ref, shallowRef, watch } from "vue";
import { getDeskUrl, isMapped, type Collection } from "../collections";
import EntryPanelForm from "./EntryPanelForm.vue";
import type { PageEntry } from "./pageEntry";

/** Picks the entry a template page shows in the editor, and edits it. */
const props = defineProps<{ collection: Collection; pageEntry: PageEntry }>();
const { entries, slug, entry, setSlug, showSaved } = props.pageEntry;
const entryOptions = computed(() =>
	entries.value.map((row) => ({ label: row.title || row.slug, value: row.slug })),
);

/** The entry in the form. It follows the page while the form has no unsaved edits. */
const shown = shallowRef<Record<string, any> | undefined>();
const form = ref<InstanceType<typeof EntryPanelForm> | null>(null);
const isElsewhere = computed(() => Boolean(form.value?.isEdited) && shown.value?.name !== entry.value?.name);
watch(
	entry,
	(next) => {
		if (!form.value?.isEdited) shown.value = next;
	},
	{ immediate: true },
);
watch(
	() => props.collection.name,
	() => (shown.value = entry.value),
);

const canLeave = async () =>
	!form.value?.isEdited ||
	confirm(`Discard the unsaved changes to ${shown.value?.title || shown.value?.slug}?`);

const pick = async (value: string | null) => {
	const next = entries.value.find((row) => row.slug === value);
	if (!next) return;
	if (next.name !== shown.value?.name && !(await canLeave())) return;
	shown.value = next;
	if (next.slug !== slug.value) setSlug(next.slug);
};

const openInDesk = (name: string) => window.open(getDeskUrl(props.collection.name, name), "_blank");

// Builder keeps the editor alive behind its other views, so only another page in the editor loses the edits
const router = (getCurrentInstance()?.proxy as any)?.$router;
const removeGuard = router?.beforeEach(
	(to: any) => to.name !== "builder" || to.params.pageId === props.collection.template_page || canLeave(),
);
onUnmounted(() => removeGuard?.());
</script>
