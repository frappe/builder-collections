<template>
	<!-- Frappe's quick filter: a text input, with a toggle between "contains" (≈) and "is" (=) at its start -->
	<div class="relative flex w-40 shrink-0">
		<TextInput v-model="value" class="w-full" :placeholder="label" :aria-label="label">
			<template #prefix>
				<span class="block w-3.5 shrink-0" aria-hidden="true" />
			</template>
		</TextInput>
		<button
			type="button"
			class="absolute start-1 top-1/2 grid size-5 -translate-y-1/2 place-items-center rounded-3 text-xs font-medium text-ink-gray-5 hover:bg-surface-gray-4 hover:text-ink-gray-8"
			:aria-label="matchesPart ? 'Contains' : 'Is'"
			:title="
				matchesPart
					? 'Contains. Click to match the whole value.'
					: 'Is. Click to match part of the value.'
			"
			@click="matchesPart = !matchesPart">
			{{ matchesPart ? "≈" : "=" }}
		</button>
	</div>
</template>

<script setup lang="ts">
import { TextInput } from "frappe-ui";

/** `matchesPart` turns the filter into a "like" filter, as Frappe's ≈ does. */
defineProps<{ label: string }>();
const value = defineModel<string>({ required: true });
const matchesPart = defineModel<boolean>("matchesPart", { default: true });
</script>
