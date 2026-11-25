<template>
	<div
		class="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-outline-gray-1 bg-surface-base px-3 py-1">
		<Breadcrumbs :items="items" />
		<div class="flex shrink-0 items-center gap-2">
			<ImportStatus :navigate="navigate" />
			<slot />
		</div>
	</div>
</template>

<script setup lang="ts">
import { Breadcrumbs } from "frappe-ui";
import { computed } from "vue";
import ImportStatus from "./collection/ImportStatus.vue";
import type { Navigate } from "./collections";

/** The dashboard's toolbar. A crumb with a path links to it; the last crumb is the open view. */
const props = defineProps<{ crumbs: { label: string; path?: string[] }[]; navigate: Navigate }>();

const items = computed(() =>
	props.crumbs.map(({ label, path }) =>
		path
			? { label, href: `/builder/dashboard/collections/${path.join("/")}`, onClick: () => props.navigate(path) }
			: { label },
	),
);
</script>
