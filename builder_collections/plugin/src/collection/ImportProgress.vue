<template>
	<!-- frappe-ui's Progress has no indeterminate state, so this one draws its track and fill -->
	<div v-if="progress.indeterminate" class="w-full space-y-[10px]">
		<span v-if="showLabel" class="text-base-medium text-ink-gray-8">{{ progress.label }}</span>
		<div
			class="relative h-[2px] overflow-hidden rounded-7 bg-surface-gray-2"
			role="progressbar"
			:aria-label="progress.label">
			<div class="import-progress-slide absolute inset-y-0 left-0 w-1/3 bg-surface-gray-10" />
		</div>
	</div>
	<Progress v-else :value="progress.value" :label="showLabel ? progress.label : ''" />
</template>

<script setup lang="ts">
import { Progress } from "frappe-ui";
import { computed } from "vue";
import type { CollectionImport } from "../resources";
import { getImportProgress } from "./importTypes";

/** An import's progress bar. A site read page by page has no total, so its bar moves without a value. */
const props = withDefaults(defineProps<{ row: CollectionImport | undefined; showLabel?: boolean }>(), {
	showLabel: true,
});
const progress = computed(() => getImportProgress(props.row));
</script>
