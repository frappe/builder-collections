<template>
	<Button v-if="running.length" :label="runningLabel" @click="show()">
		<template #prefix><LoadingIndicator class="size-3.5 text-ink-gray-5" /></template>
	</Button>
	<!-- once none runs, past imports and their logs stay one click away -->
	<Button
		v-else-if="imports.length"
		:icon="lucideIcon('lucide-history')"
		aria-label="Imports"
		title="Imports"
		@click="show()" />

	<Dialog v-model:open="open" :title="selected ? describeRoute(selected) : 'Imports'" size="2xl">
		<div v-if="selected" class="flex flex-col gap-4">
			<button
				type="button"
				class="flex items-center gap-1 self-start text-p-sm text-ink-gray-6 hover:text-ink-gray-9"
				@click="selectedName = ''">
				<span class="lucide-chevron-left size-4" aria-hidden="true" />
				All imports
			</button>
			<ImportProgress v-if="isActive(selected)" :row="selected" />
			<div class="flex flex-wrap items-center gap-2 text-p-sm text-ink-gray-7">
				<span>{{ getImportResult(selected).text }}</span>
				<Badge
					v-if="getImportResult(selected).badge"
					size="sm"
					:theme="getImportResult(selected).theme"
					:label="getImportResult(selected).badge" />
				<span class="text-ink-gray-5">
					· {{ new Date(selected.creation.replace(" ", "T")).toLocaleString() }}
				</span>
			</div>
			<div v-if="selected.log" class="overflow-hidden rounded-6 border border-outline-gray-2">
				<p
					class="border-b border-outline-gray-2 bg-surface-gray-1 px-3 py-1.5 text-p-xs font-medium text-ink-gray-5">
					Not imported
				</p>
				<ScrollArea viewportClass="max-h-[45vh] overscroll-y-none">
					<ImportLog :log="selected.log" :status="selected.status" />
				</ScrollArea>
			</div>
			<p v-else-if="!isActive(selected)" class="text-p-sm text-ink-gray-6">No problems.</p>
		</div>

		<ScrollArea v-else viewportClass="max-h-[60vh] overscroll-y-none">
			<section v-for="group in groups" :key="group.label" class="pb-3">
				<p class="py-1.5 text-p-xs font-medium text-ink-gray-5">{{ group.label }}</p>
				<div class="divide-y divide-outline-gray-1 border-y border-outline-gray-1">
					<button
						v-for="row in group.rows"
						:key="row.name"
						type="button"
						class="flex w-full flex-col gap-2 py-2.5 text-left hover:bg-surface-gray-1"
						@click="selectedName = row.name">
						<span class="flex w-full min-w-0 items-center gap-3">
							<span class="min-w-0 flex-1 truncate text-p-sm text-ink-gray-8">
								{{ describeRoute(row) }}
							</span>
							<span v-if="isActive(row)" class="shrink-0 text-p-xs text-ink-gray-6">
								{{ getImportProgress(row).label }}
							</span>
							<template v-else>
								<span class="hidden shrink-0 text-p-xs text-ink-gray-6 sm:inline">
									{{ getImportResult(row).text }}
								</span>
								<Badge
									v-if="getImportResult(row).badge"
									size="sm"
									:theme="getImportResult(row).theme"
									:label="getImportResult(row).badge" />
							</template>
							<span
								class="w-16 shrink-0 text-right text-p-xs text-ink-gray-5"
								:title="new Date(row.creation.replace(' ', 'T')).toLocaleString()">
								{{ getTimeAgo(row.creation) }}
							</span>
							<span
								class="lucide-chevron-right size-3.5 shrink-0 text-ink-gray-4"
								aria-hidden="true" />
						</span>
						<ImportProgress v-if="isActive(row)" :row="row" :showLabel="false" />
					</button>
				</div>
			</section>
			<p v-if="!imports.length" class="py-3 text-p-sm text-ink-gray-5">No imports yet.</p>
		</ScrollArea>

		<template v-if="selected" #actions>
			<div class="flex justify-end gap-2">
				<Button label="Open collection" @click="openCollection(selected)" />
				<Button
					v-if="!isActive(selected)"
					variant="solid"
					label="Run again"
					:loading="isRerunning"
					@click="runAgain(selected)" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Badge, Button, Dialog, LoadingIndicator, ScrollArea, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { collections, type Navigate } from "../collections";
import { showError } from "../errors";
import {
	accessResource,
	callMethod,
	importsResource,
	IMPORT_DOCTYPE,
	onListUpdate,
	type CollectionImport,
} from "../resources";
import ImportLog from "./ImportLog.vue";
import ImportProgress from "./ImportProgress.vue";
import { getDayGroup, getImportProgress, getImportResult, getTimeAgo } from "./importTypes";

/** The imports, newest first and grouped by day. A row opens its import: progress, result and log, with
 * Run again, which retries what failed as the import skips what it made before. */
const props = defineProps<{ navigate: Navigate }>();

const ACTIVE = ["Queued", "Running"];

const open = ref(false);
const selectedName = ref("");
const isRerunning = ref(false);
const imports = computed(() => importsResource.data ?? []);
const running = computed(() => imports.value.filter(isActive));
const selected = computed(() => imports.value.find((row) => row.name === selectedName.value));
const runningLabel = computed(() =>
	running.value.length === 1 ? "1 import running" : `${running.value.length} imports running`,
);
const groups = computed(() =>
	["Today", "Yesterday", "Earlier"]
		.map((label) => ({ label, rows: imports.value.filter((row) => getDayGroup(row.creation) === label) }))
		.filter((group) => group.rows.length),
);

function isActive(row: CollectionImport) {
	return ACTIVE.includes(row.status);
}

const getLabel = (collection: string) =>
	collections.value.find((row) => row.name === collection)?.label ?? collection;
const getHost = (source: string) => {
	try {
		const config = JSON.parse(source);
		return new URL(config.url || config.index_url).host;
	} catch {
		return "a file";
	}
};
const describeRoute = (row: CollectionImport) => `${getHost(row.source)} → ${getLabel(row.collection)}`;

/** The header button opens the list, or straight to the one import that runs. */
const show = () => {
	selectedName.value = running.value.length === 1 ? running.value[0].name : "";
	open.value = true;
};

const openCollection = (row: CollectionImport) => {
	open.value = false;
	props.navigate([row.collection]);
};

const runAgain = async (row: CollectionImport) => {
	isRerunning.value = true;
	try {
		const started = await callMethod("rerun_import", { name: row.name });
		await importsResource.reload();
		selectedName.value = started.name;
	} catch (error) {
		showError(error);
	} finally {
		isRerunning.value = false;
	}
};

watch(
	() => accessResource.data?.can_import,
	(canImport) => canImport && importsResource.reload(),
	{ immediate: true },
);
onListUpdate(
	() => (accessResource.data?.can_import ? [IMPORT_DOCTYPE] : []),
	() => importsResource.reload(),
);

/** An import that was running when this view last looked, and has ended since. */
const tellWhenDone = (now: CollectionImport[], before: CollectionImport[] | undefined) => {
	const wasActive = new Set((before ?? []).filter(isActive).map((row) => row.name));
	for (const row of now.filter((row) => wasActive.has(row.name) && !isActive(row))) {
		const label = getLabel(row.collection);
		if (row.status === "Done") toast.success(`Imported ${row.imported} entries into ${label}.`);
		else toast.error(`The import into ${label} failed. See its log.`);
	}
};
watch(imports, tellWhenDone);
</script>
