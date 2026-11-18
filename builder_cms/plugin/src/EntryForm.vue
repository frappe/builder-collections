<template>
	<CMSHeader
		:crumbs="[
			{ label: 'CMS', path: [] },
			{ label: collection.label, path: [collection.name] },
			{ label: isNew ? 'New Entry' : doc.title || entry },
		]"
		:navigate="navigate">
		<Dropdown v-if="actions.length" :options="actions" align="end">
			<template #trigger>
				<Button label="Actions" :icon-right="lucideIcon('lucide-chevrons-up-down')" />
			</template>
		</Dropdown>
		<Button variant="solid" label="Save" :loading="isSaving" :disabled="isLoading" @click="save" />
	</CMSHeader>

	<div v-if="isLoading" class="flex flex-1 items-center justify-center">
		<LoadingIndicator class="size-5 text-ink-gray-5" />
	</div>
	<div v-else ref="split" class="flex min-h-0 flex-1">
		<div
			class="relative min-w-0"
			:class="showsPreview ? 'shrink-0 border-r border-outline-gray-1' : 'flex-1'"
			:style="showsPreview ? { width: `${formWidth}px` } : {}">
			<!-- as Builder's panel resizer -->
			<div
				v-if="showsPreview"
				class="absolute right-0 top-0 z-10 h-full w-1 hover:cursor-ew-resize"
				:class="{ 'bg-surface-gray-3': isResizing }"
				@pointerdown.prevent="startResize" />
			<div class="no-scrollbar h-full overflow-y-auto">
				<div class="mx-auto flex w-full max-w-2xl flex-col gap-5 px-5 pb-24 pt-8">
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
		</div>
		<EntryPagePreview v-if="showsPreview" :collection="collection" :entry="doc" />
	</div>
</template>

<script setup lang="ts">
import { confirm } from "builder/internal/utils/helpers";
import { Button, call, Dropdown, LoadingIndicator, toast } from "frappe-ui";
import { lucideIcon } from "builder";
import { computed, getCurrentInstance, ref, watch } from "vue";
import CMSHeader from "./CMSHeader.vue";
import type { Collection, Navigate } from "./collections";
import { useEntryDraft } from "./entryDraft";
import { useSaveShortcut } from "./saveShortcut";
import EntryPagePreview from "./EntryPagePreview.vue";
import { showError } from "./errors";
import FieldInput from "./fields/FieldInput.vue";

/** `entry` is an entry's name, or "new". */
const props = defineProps<{ collection: Collection; entry: string; navigate: Navigate }>();

const {
	isNew,
	fields,
	doc,
	saved,
	isLoading,
	isSaving,
	setValue,
	save: saveDraft,
} = useEntryDraft(props.collection, props.entry);

// the choice holds for every entry, as a view setting
const PREVIEW_KEY = "builder_cms:entryPreview";
// off until the user turns it on
const isPreviewShown = ref(localStorage.getItem(PREVIEW_KEY) === "shown");
watch(isPreviewShown, (shown) => localStorage.setItem(PREVIEW_KEY, shown ? "shown" : "hidden"));
const showsPreview = computed(() => isPreviewShown.value && Boolean(props.collection.template_page));

// Builder's router gives the editor's address, its base path included. The editor takes the slug from
// the address, so the page opens on this entry. A new entry has no page data yet
const router = (getCurrentInstance()?.proxy as any)?.$router;
const editHref = computed(() => {
	if (isNew || !props.collection.template_page || !router) return null;
	const pageId = props.collection.template_page;
	return router.resolve({ name: "builder", params: { pageId }, query: { slug: saved.value?.slug } })
		.href as string;
});

// the form keeps room for its inputs, and the preview for a phone
const MIN_WIDTH = 360;
const WIDTH_KEY = "builder_cms:entryFormWidth";
const formWidth = ref(Number(localStorage.getItem(WIDTH_KEY)) || 480);
const split = ref<HTMLElement | null>(null);
const isResizing = ref(false);

/** The handle holds the pointer, so the drag goes on over the preview's frame. */
const startResize = (event: PointerEvent) => {
	const handle = event.currentTarget as HTMLElement;
	const [startX, startWidth] = [event.clientX, formWidth.value];
	const maxWidth = (split.value?.clientWidth ?? 0) - MIN_WIDTH;
	const move = (moved: PointerEvent) =>
		(formWidth.value = Math.max(MIN_WIDTH, Math.min(maxWidth, startWidth + moved.clientX - startX)));
	const stop = () => {
		isResizing.value = false;
		handle.removeEventListener("pointermove", move);
		localStorage.setItem(WIDTH_KEY, String(formWidth.value));
	};
	isResizing.value = true;
	handle.setPointerCapture(event.pointerId);
	handle.addEventListener("pointermove", move);
	handle.addEventListener("lostpointercapture", stop, { once: true });
};

const save = async () => {
	try {
		const result = await saveDraft();
		toast.success("Saved.");
		if (isNew) props.navigate([props.collection.name, "entries", result.name], { replace: true });
	} catch (error) {
		showError(error);
	}
};

useSaveShortcut(save, () => !isLoading.value && !isSaving.value);

const remove = async () => {
	if (!(await confirm(`Delete ${doc.value.title || props.entry}? This cannot be undone.`))) return;
	try {
		await call("frappe.client.delete", { doctype: props.collection.name, name: props.entry });
		props.navigate([props.collection.name]);
	} catch (error) {
		showError(error);
	}
};

// window.open keeps this tab as the opener, so the new tab starts with a copy of its session
// storage, and an editor running a plugin from its dev server opens with that plugin too
const openEditor = () => editHref.value && window.open(editHref.value, "_blank");

const actions = computed(() =>
	[
		props.collection.template_page && {
			label: isPreviewShown.value ? "Hide Preview" : "Show Preview",
			icon: lucideIcon(isPreviewShown.value ? "lucide-eye-off" : "lucide-eye"),
			onClick: () => (isPreviewShown.value = !isPreviewShown.value),
		},
		editHref.value && {
			label: "Edit Template Page",
			icon: lucideIcon("lucide-layout-template"),
			onClick: openEditor,
		},
		!isNew && { label: "Delete", icon: lucideIcon("lucide-trash-2"), theme: "red", onClick: remove },
	].filter(Boolean),
);
</script>
