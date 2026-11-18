<template>
	<!-- Desk's sort control: the direction, and the field it sorts by -->
	<div class="flex">
		<Button
			class="rounded-r-none"
			:icon="
				lucideIcon(order === 'asc' ? 'lucide-arrow-up-narrow-wide' : 'lucide-arrow-down-wide-narrow')
			"
			:aria-label="order === 'asc' ? 'Ascending' : 'Descending'"
			@click="order = order === 'asc' ? 'desc' : 'asc'" />
		<Dropdown :options="dropdownOptions" align="end">
			<template #trigger>
				<Button
					class="rounded-l-none border-l border-outline-gray-2"
					:label="options.find((option) => option.value === field)?.label"
					:icon-right="lucideIcon('lucide-chevron-down')" />
			</template>
		</Dropdown>
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, Dropdown } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{ options: { value: string; label: string }[] }>();
const field = defineModel<string>("field", { required: true });
const order = defineModel<"asc" | "desc">("order", { required: true });

const dropdownOptions = computed(() =>
	props.options.map((option) => ({ label: option.label, onClick: () => (field.value = option.value) })),
);
</script>
