<template>
	<Dialog v-model:open="open" :title="selected ? describeRoute(selected) : 'Imports'" size="2xl">
		<template v-if="selected" #title>
			<div class="-ml-1.5 flex items-center gap-1">
				<Button
					variant="ghost"
					:icon="lucideIcon('lucide-chevron-left')"
					aria-label="All imports"
					tooltip="All imports"
					@click="selectedName = ''" />
				<!-- as the Dialog's own title -->
				<h3 class="min-w-0 text-2xl-semibold leading-6 text-ink-gray-8">{{ describeRoute(selected) }}</h3>
			</div>
		</template>
		<div v-if="selected" class="flex flex-col gap-4">
			<ImportProgress v-if="isImportActive(selected)" :row="selected" />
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
			<p v-else class="text-p-sm text-ink-gray-6">
				{{ isImportActive(selected) ? "No problems so far." : "No problems." }}
			</p>
		</div>

		<!-- wider than the dialog's column, so a row's hover has padding and its text stays in line with the title -->
		<ScrollArea v-else class="-mx-3" viewportClass="max-h-[60vh] overscroll-y-none">
			<section v-for="group in groups" :key="group.label" class="px-3 pb-3">
				<p class="py-1.5 text-p-xs font-medium text-ink-gray-5">{{ group.label }}</p>
				<div class="divide-y divide-outline-gray-1 border-y border-outline-gray-1">
					<div v-for="row in group.rows" :key="row.name" class="flex flex-col py-0.5">
						<button
							type="button"
							class="-mx-3 flex min-w-0 items-center gap-3 rounded-5 px-3 py-2.5 text-left hover:bg-surface-gray-1"
							@click="selectedName = row.name">
							<span class="min-w-0 flex-1 truncate text-p-sm text-ink-gray-8">
								{{ describeRoute(row) }}
							</span>
							<span v-if="isImportActive(row)" class="shrink-0 text-p-xs text-ink-gray-6">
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
						</button>
					</div>
				</div>
			</section>
			<p v-if="!imports.length" class="px-3 py-3 text-p-sm text-ink-gray-5">No imports yet.</p>
		</ScrollArea>

		<template v-if="selected" #actions>
			<div class="flex justify-end gap-2">
				<Button autofocus label="Open collection" @click="openCollection(selected)" />
				<Button
					v-if="!isImportActive(selected)"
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
import { Badge, Button, Dialog, ScrollArea } from "frappe-ui";
import { computed, ref, watch } from "vue";
import type { Navigate } from "../collections";
import { showError } from "../errors";
import { callMethod, importsResource, type CollectionImport } from "../resources";
import ImportLog from "./ImportLog.vue";
import ImportProgress from "./ImportProgress.vue";
import {
	getCollectionLabel,
	getDayGroup,
	getImportProgress,
	getImportResult,
	getTimeAgo,
	isImportActive,
} from "./importTypes";

/** The imports, newest first and grouped by day: all of them, or a collection's. A row opens its import:
 * progress, result and log, with Run again, which retries what failed as the import skips what it made
 * before. It opens straight to the one import that runs. */
const props = defineProps<{ navigate: Navigate; collection?: string }>();
const open = defineModel<boolean>("open", { required: true });

const selectedName = ref("");
const isRerunning = ref(false);
const imports = computed(() =>
	(importsResource.data ?? []).filter((row) => !props.collection || row.collection === props.collection),
);
const selected = computed(() => imports.value.find((row) => row.name === selectedName.value));
const groups = computed(() =>
	["Today", "Yesterday", "Earlier"]
		.map((label) => ({ label, rows: imports.value.filter((row) => getDayGroup(row.creation) === label) }))
		.filter((group) => group.rows.length),
);

const getHost = (source: string) => {
	try {
		const config = JSON.parse(source);
		return new URL(config.url || config.index_url).host;
	} catch {
		return "a file";
	}
};
const describeRoute = (row: CollectionImport) =>
	`${getHost(row.source)} → ${getCollectionLabel(row.collection)}`;

watch(open, (isOpen) => {
	const running = imports.value.filter(isImportActive);
	if (isOpen) selectedName.value = running.length === 1 ? running[0].name : "";
});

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
</script>
