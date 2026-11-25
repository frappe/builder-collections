<template>
	<Dialog v-model:open="open" :title="title" size="2xl">
		<div class="flex flex-col gap-4">
			<div class="flex gap-1.5">
				<div
					v-for="(_title, index) in STEPS"
					:key="index"
					class="h-1 flex-1 rounded-full"
					:class="index <= step ? 'bg-surface-gray-7' : 'bg-surface-gray-3'" />
			</div>

			<template v-if="step === 0">
				<Combobox v-model="sourceType" label="Import from" :options="sourceOptions" />
				<form v-if="!sourceKind.accept" @submit.prevent="url.trim() && readSource()">
					<FormControl
						v-model="url"
						label="Address"
						placeholder="https://jane.dev"
						:description="sourceKind.description"
						autofocus />
				</form>
				<div v-else class="flex flex-col gap-1.5">
					<FormLabel label="File" />
					<button
						type="button"
						class="flex h-24 w-full flex-col items-center justify-center gap-1.5 rounded-4 border border-dashed bg-surface-gray-1 px-4 text-p-sm text-ink-gray-5 transition-colors hover:border-outline-gray-3"
						:class="isDragging ? 'border-outline-gray-4' : 'border-outline-gray-2'"
						@click="chooseFile"
						@dragover.prevent="isDragging = true"
						@dragleave="isDragging = false"
						@drop.prevent="dropFile">
						<span
							:class="file ? 'lucide-file-check' : 'lucide-upload'"
							class="size-4 text-ink-gray-6" />
						<span v-if="file" class="max-w-full truncate text-ink-gray-8">{{ file.name }}</span>
						<span v-else>Drop the file here, or click to choose it</span>
					</button>
					<p class="text-p-xs text-ink-gray-5">{{ sourceKind.description }}</p>
				</div>
			</template>

			<div v-else-if="step === 1 && preview" class="flex flex-col gap-4">
				<FormControl
					v-if="!props.collection"
					v-model="collection"
					type="select"
					label="Import into"
					:options="collectionOptions" />
				<template v-if="!collection">
					<FormControl v-model="label" label="Collection name" />
					<p class="text-p-sm text-ink-gray-5">
						Fields:
						{{ preview.columns.map((column) => column.label).join(", ") }}.
					</p>
				</template>
				<template v-else>
					<ImportFieldMap
						v-model:fieldMap="fieldMap"
						v-model:defaults="defaults"
						v-model:createMissing="createMissing"
						:fields="targetFields"
						:columns="preview.columns"
						:records="preview.sample_records"
						:read="preview.read"
						:check="check"
						:collectionLabel="collectionLabel" />
					<FormControl
						v-model="updateExisting"
						type="checkbox"
						label="Update existing entries"
						description="Matched by slug. Otherwise they are skipped." />
				</template>
			</div>

			<template v-else-if="step === 2 && preview">
				<p class="text-p-base text-ink-gray-7">{{ summary }}</p>
				<div
					class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2 bg-surface-gray-1">
					<div v-for="record in preview.sample_records" :key="record.slug" class="px-3 py-2">
						<p class="truncate text-p-sm font-medium leading-snug text-ink-gray-8">
							{{ record.title }}
						</p>
						<p class="mt-0.5 truncate text-p-xs leading-snug text-ink-gray-5">
							{{ describeRecord(record) }}
						</p>
						<p
							v-if="getText(record)"
							class="mt-1 line-clamp-2 text-p-xs leading-snug text-ink-gray-6">
							{{ getText(record) }}
						</p>
					</div>
				</div>
				<p v-for="line in notes" :key="line" class="text-p-sm text-ink-amber-6">{{ line }}</p>
			</template>

			<div v-else-if="step === 3" class="flex flex-col gap-3">
				<ImportProgress :row="startedImport" />
				<div
					v-if="isFinished && startedImport?.log"
					class="overflow-hidden rounded-6 border border-outline-gray-2">
					<p
						class="border-b border-outline-gray-2 bg-surface-gray-1 px-3 py-1.5 text-p-xs font-medium text-ink-gray-5">
						Not imported
					</p>
					<ScrollArea viewportClass="max-h-[35vh] overscroll-y-none">
						<ImportLog :log="startedImport.log" :status="startedImport.status" />
					</ScrollArea>
				</div>
				<p v-if="startedImport" class="text-p-sm text-ink-gray-6">
					{{ describeImportCounts(startedImport) }}
				</p>
				<p class="text-p-base text-ink-gray-7">
					{{ isFinished ? doneMessage : "You can close this. The import runs in the background." }}
				</p>
			</div>

			<ul v-if="step === 1 && generalProblems.length" class="m-0 flex list-none flex-col gap-1 p-0">
				<li
					v-for="problem in generalProblems"
					:key="problem.message"
					class="text-p-sm text-ink-red-6">
					{{ problem.message }}
				</li>
			</ul>
			<p v-if="error" class="text-p-sm text-ink-red-6">{{ error }}</p>
		</div>

		<template #actions="{ close }">
			<div class="flex items-center justify-between gap-2">
				<Button v-if="step === 1 || step === 2" label="Back" @click="step--" />
				<span v-else />
				<div class="flex gap-2">
					<Button
						v-if="step === 0"
						variant="solid"
						label="Continue"
						:loading="isLoading"
						:disabled="!hasSource"
						@click="readSource" />
					<Button
						v-else-if="step === 1"
						variant="solid"
						label="Continue"
						:loading="isLoading"
						:disabled="!canContinue"
						@click="step = 2" />
					<Button
						v-else-if="step === 2"
						variant="solid"
						label="Start import"
						:loading="isLoading"
						@click="startImport" />
					<template v-else>
						<Button label="Open collection" @click="(close(), navigate([targetCollection]))" />
						<Button variant="solid" label="Done" @click="close" />
					</template>
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, Combobox, Dialog, FormControl, FormLabel, ScrollArea, upload } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { collections, isMapped, loadCollections, type Collection, type Navigate } from "../collections";
import { getErrorMessage } from "../errors";
import { callMethod, getFieldsResource, importsResource, useResourceFor } from "../resources";
import ImportFieldMap from "./ImportFieldMap.vue";
import ImportLog from "./ImportLog.vue";
import ImportProgress from "./ImportProgress.vue";
import {
	describeImportCounts,
	IMPORT_SOURCES,
	type ImportCheck,
	type ImportPreview,
	type ImportRecord,
} from "./importTypes";

/** Imports a blog, a CSV, or a WordPress or Medium export. A blog with no feed is for Bob, who writes
 * a scrape recipe. Opened from a collection, it imports into that collection. */
const props = defineProps<{ navigate: Navigate; collection?: Collection }>();
const open = defineModel<boolean>("open", { required: true });

const STEPS = ["Import", "Map fields", "Review", "Importing"];

const step = ref(0);
const sourceType = ref("feed");
const url = ref("");
const file = ref<File | null>(null);
const preview = ref<ImportPreview | null>(null);
/** an owned collection's name, or "" for a new collection */
const collection = ref("");
const label = ref("");
const fieldMap = ref<Record<string, string>>({});
const defaults = ref<Record<string, unknown>>({});
const createMissing = ref<string[]>([]);
const updateExisting = ref(false);
const check = ref<ImportCheck | null>(null);
const targetCollection = ref("");
const startedName = ref("");
const isLoading = ref(false);
const error = ref("");

const resetMapping = () => {
	fieldMap.value = {};
	defaults.value = {};
	createMissing.value = [];
	check.value = null;
};

watch(open, (isOpen) => {
	if (!isOpen) return;
	step.value = 0;
	url.value = "";
	file.value = null;
	preview.value = null;
	collection.value = props.collection?.name ?? "";
	updateExisting.value = false;
	resetMapping();
	error.value = "";
});

const sourceOptions = IMPORT_SOURCES.map(({ value, label, icon, summary }) => ({
	value,
	label,
	icon,
	description: summary,
}));
// a cleared select falls back on the first source, so the step always has an input
const sourceKind = computed(
	() => IMPORT_SOURCES.find((source) => source.value === sourceType.value) ?? IMPORT_SOURCES[0],
);
const title = computed(() => {
	if (step.value === 3 && startedImport.value?.status === "Done") return "Import done";
	if (step.value === 3 && startedImport.value?.status === "Failed") return "Import failed";
	return STEPS[step.value];
});
const isDragging = ref(false);

watch(sourceType, () => {
	url.value = "";
	file.value = null;
	error.value = "";
});
const hasSource = computed(() => (sourceKind.value.accept ? Boolean(file.value) : Boolean(url.value.trim())));
const collectionOptions = computed(() => [
	{ label: "A new collection", value: "" },
	...collections.value
		.filter((row) => !isMapped(row))
		.map((row) => ({ label: row.label, value: row.name })),
]);
const fieldsResource = useResourceFor(() => collection.value, getFieldsResource);
const targetFields = computed(() =>
	(fieldsResource.value?.data ?? []).filter((field) => !["title", "slug"].includes(field.fieldname)),
);
const targetLabel = computed(
	() => collections.value.find((row) => row.name === targetCollection.value)?.label ?? label.value,
);
const canContinue = computed(() =>
	collection.value ? Boolean(check.value) && !check.value!.problems.length : Boolean(label.value.trim()),
);

const chooseFile = () => {
	const input = document.createElement("input");
	input.type = "file";
	input.accept = sourceKind.value.accept ?? "";
	input.onchange = () => (file.value = input.files?.[0] ?? null);
	input.click();
};

/** A dropped file must be of a type the source reads, as the picker only offers those. */
const dropFile = (event: DragEvent) => {
	isDragging.value = false;
	const dropped = event.dataTransfer?.files[0];
	if (!dropped) return;
	const extensions = (sourceKind.value.accept ?? "").split(",").filter((type) => type.startsWith("."));
	const isAccepted = extensions.some((extension) => dropped.name.toLowerCase().endsWith(extension));
	error.value = isAccepted ? "" : `Drop a ${extensions.join(" or ")} file.`;
	file.value = isAccepted ? dropped : file.value;
};

/** Runs one server step, and shows its error in the dialog. */
const run = async (work: () => Promise<void>) => {
	isLoading.value = true;
	error.value = "";
	try {
		await work();
	} catch (failure) {
		error.value = getErrorMessage(failure);
	} finally {
		isLoading.value = false;
	}
};

const readSource = () =>
	run(async () => {
		const source = sourceKind.value.accept
			? { type: sourceType.value, file_url: (await upload(file.value!, { private: true })).file_url }
			: { type: sourceType.value, url: url.value.trim() };
		preview.value = await callMethod("preview_import", { source });
		label.value = file.value ? file.value.name.replace(/\.[^.]+$/, "") : "Blog Posts";
		resetMapping();
		step.value = 1;
		await checkImport();
	});

/** The server picks the first mapping. After that the dialog's own mapping is checked, as it changes. */
const checkImport = async () => {
	if (!collection.value || !preview.value) return;
	const isFirst = !check.value;
	const result: ImportCheck = await callMethod("check_import", {
		columns: preview.value.columns,
		column_values: preview.value.column_values,
		filled: preview.value.filled,
		read: preview.value.read,
		record_names: preview.value.record_names,
		collection: collection.value,
		field_map: isFirst ? null : fieldMap.value,
		defaults: defaults.value,
		create_missing: createMissing.value,
	});
	// a reference's missing names are created unless the user says otherwise, as the source names them
	const creatable = Object.keys(result.unmatched).filter((name) => result.can_create[name]);
	if (isFirst) {
		fieldMap.value = result.field_map;
		createMissing.value = creatable;
	}
	check.value = result;
};

watch(collection, () => {
	resetMapping();
	run(checkImport);
});
watch([fieldMap, defaults, createMissing], () => check.value && run(checkImport), { deep: true });

const summary = computed(() => {
	const count = preview.value?.count;
	const target = collection.value
		? collections.value.find((row) => row.name === collection.value)?.label
		: `the new collection ${label.value}`;
	const entries = count == null ? "Entries" : `${count} ${count === 1 ? "entry" : "entries"}`;
	return `${entries} into ${target}, as drafts:`;
});

/** What the import reports before it starts: records it cannot read, the entries it makes, and for a
 * website, what to do when its guess of the recipe is wrong. */
const notes = computed(() =>
	[
		...(preview.value?.source.type === "scrape"
			? ["If these posts look wrong, ask Bob to import the site."]
			: []),
		...(preview.value?.failures.length
			? [`${preview.value.failures.length} unreadable records will be skipped.`]
			: []),
		...createMissing.value.map((fieldname) => {
			const field = targetFields.value.find((row) => row.fieldname === fieldname);
			// a name typed for every entry, or the names no entry has
			const names = getColumnFor(fieldname)
				? (check.value?.unmatched[fieldname] ?? [])
				: [defaults.value[fieldname]];
			return names.length ? `New entries in ${field?.label ?? fieldname}: ${names.join(", ")}.` : "";
		}),
	].filter(Boolean),
);

const getColumnFor = (fieldname: string) => Object.values(fieldMap.value).includes(fieldname);
const collectionLabel = computed(
	() => collections.value.find((row) => row.name === collection.value)?.label ?? "",
);
/** Problems that belong to a field show in its row. Only the rest show under the map. */
const generalProblems = computed(() =>
	(check.value?.problems ?? []).filter(
		(problem) => !problem.field || !targetFields.value.some((field) => field.fieldname === problem.field),
	),
);

const describeRecord = (record: ImportRecord) =>
	(preview.value?.columns ?? [])
		.map((column) => {
			const value = record.values[column.name];
			if (value == null || value === "" || (Array.isArray(value) && !value.length)) return "";
			if (column.kind === "html") return value.images ? `${value.images} images` : "";
			if (column.kind === "date") return new Date(value).toLocaleDateString();
			if (column.kind === "image") return "Cover image";
			return Array.isArray(value) ? value.join(", ") : String(value).slice(0, 40);
		})
		.filter(Boolean)
		.slice(0, 4)
		.join(" · ");

const getText = (record: ImportRecord) => {
	const column = preview.value?.columns.find((row) => row.kind === "html");
	return column ? record.values[column.name]?.text : "";
};

const startImport = () =>
	run(async () => {
		const started = await callMethod("start_import", {
			source: preview.value!.source,
			collection: collection.value || null,
			label: collection.value ? null : label.value.trim(),
			field_map: collection.value ? fieldMap.value : null,
			defaults: defaults.value,
			create_missing: createMissing.value,
			update_existing: updateExisting.value,
			total: preview.value!.count,
		});
		targetCollection.value = started.collection;
		startedName.value = started.name;
		await Promise.all([loadCollections(), importsResource.reload()]);
		step.value = 3;
	});

/** The import this dialog started, kept live by the header's imports list, which hears every change. */
const startedImport = computed(() => importsResource.data?.find((row) => row.name === startedName.value));
const isFinished = computed(() => ["Done", "Failed"].includes(startedImport.value?.status ?? ""));

/** How far the import is. A site read page by page has no count until the import ends, so its bar moves
 * without a value. */

/** What the finished import made. An import whose every record failed made nothing, so it says so. */
const doneMessage = computed(() => {
	const row = startedImport.value;
	if (row && !row.imported && !row.updated) {
		return row.skipped ? "Nothing new to import." : "Nothing imported. See why above.";
	}
	return `Imported into ${targetLabel.value} as drafts.`;
});
</script>
