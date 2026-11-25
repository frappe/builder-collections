<template>
	<Button v-if="running.length" :label="runningLabel" @click="isOpen = true">
		<template #prefix><LoadingIndicator class="size-3.5 text-ink-gray-5" /></template>
	</Button>
	<ImportHistory v-model:open="isOpen" :navigate="navigate" />
</template>

<script setup lang="ts">
import { Button, LoadingIndicator, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import type { Navigate } from "../collections";
import { accessResource, importsResource, IMPORT_DOCTYPE, onListUpdate, type CollectionImport } from "../resources";
import ImportHistory from "./ImportHistory.vue";
import { getCollectionLabel, isImportActive } from "./importTypes";

/** The header's running imports, and a toast on every screen when one ends. Past imports open from their
 * collection's page. */
defineProps<{ navigate: Navigate }>();

const isOpen = ref(false);
const imports = computed(() => importsResource.data ?? []);
const running = computed(() => imports.value.filter(isImportActive));
const runningLabel = computed(() =>
	running.value.length === 1 ? "1 import running" : `${running.value.length} imports running`,
);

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
	const wasActive = new Set((before ?? []).filter(isImportActive).map((row) => row.name));
	for (const row of now.filter((row) => wasActive.has(row.name) && !isImportActive(row))) {
		const label = getCollectionLabel(row.collection);
		if (row.status === "Done") toast.success(`Imported ${row.imported} entries into ${label}.`);
		else toast.error(`The import into ${label} failed. See its log.`);
	}
};
watch(imports, tellWhenDone);
</script>
