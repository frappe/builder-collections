<template>
	<!-- Desk's empty list (frappe.ui.empty_state), class for class -->
	<div class="flex min-h-48 flex-col items-center justify-center gap-3 text-center">
		<div class="flex size-11 items-center justify-center rounded-full bg-surface-gray-2 text-ink-gray-5">
			<component :is="lucideIcon(icon)" class="size-5" />
		</div>
		<div class="flex flex-col items-center gap-1">
			<div class="text-base-medium text-ink-gray-8">{{ title }}</div>
			<div class="max-w-sm text-p-sm text-ink-gray-5">{{ description }}</div>
		</div>
		<div v-if="$slots.default" class="flex flex-wrap items-center justify-center gap-2">
			<slot />
		</div>
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";

defineProps<{ title: string; description: string; icon: string }>();
</script>
