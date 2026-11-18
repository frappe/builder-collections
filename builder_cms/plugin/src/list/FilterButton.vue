<!--
  Frappe's Filter control (@framework/ui Filter.vue), on the same frappe-ui pieces: with no filters a
  field picker, then a popover of "Where / And" rows that apply as they change.
-->
<template>
	<Combobox
		v-if="!conditions.length"
		:options="fieldOptions"
		:modelValue="null"
		@update:selectedOption="add">
		<template #trigger>
			<Button label="Filter" :icon-left="lucideIcon('lucide-list-filter')" />
		</template>
	</Combobox>

	<Popover v-else ref="popover" side="bottom" align="end">
		<template #trigger="{ close }">
			<div class="flex items-center">
				<Button
					label="Filter"
					class="relative rounded-r-none"
					:icon-left="lucideIcon('lucide-list-filter')">
					<template #suffix>
						<div
							class="flex h-5 w-5 items-center justify-center rounded-[5px] bg-surface-base pt-px text-xs-medium text-ink-gray-8 shadow-sm">
							{{ conditions.length }}
						</div>
					</template>
				</Button>
				<Button
					aria-label="Clear All Filters"
					class="relative rounded-l-none border-l"
					:icon="lucideIcon('lucide-x')"
					@click.stop="clearAll(close)" />
			</div>
		</template>
		<template #default="{ close }">
			<div class="min-w-72 p-2 sm:min-w-[400px]">
				<div class="mb-3 grid grid-cols-[auto_auto_auto_auto_auto] items-center gap-x-2 gap-y-3">
					<template v-for="(condition, index) in conditions" :key="index">
						<div class="w-13 pl-2 text-end text-base text-ink-gray-5">
							{{ index === 0 ? "Where" : "And" }}
						</div>
						<div class="min-w-[140px]">
							<Combobox
								class="w-full"
								trigger="button"
								variant="subtle"
								size="md"
								:modelValue="condition[0]"
								:options="fieldOptions"
								placeholder="Select field"
								@update:selectedOption="
									(option: FieldOption | null) => option && set(index, 0, option.value)
								" />
						</div>
						<div>
							<Select
								class="w-full"
								:modelValue="condition[1]"
								:options="OPERATORS"
								placeholder="Equals"
								@update:modelValue="(operator: string) => set(index, 1, operator)" />
						</div>
						<div class="w-[180px]">
							<TextInput
								class="w-full"
								:modelValue="condition[2]"
								placeholder="Value"
								@update:modelValue="(value: string) => set(index, 2, value)" />
						</div>
						<Button
							variant="ghost"
							:icon="lucideIcon('lucide-x')"
							aria-label="Remove filter"
							@click="remove(index)" />
					</template>
				</div>
				<div class="flex items-center justify-between gap-2">
					<Combobox :options="fieldOptions" :modelValue="null" @update:selectedOption="add">
						<template #trigger>
							<Button
								class="!text-ink-gray-5"
								variant="ghost"
								label="Add Filter"
								:icon-left="lucideIcon('lucide-plus')" />
						</template>
					</Combobox>
					<Button
						class="!text-ink-gray-5"
						variant="ghost"
						label="Clear All Filters"
						@click="clearAll(close)" />
				</div>
			</div>
		</template>
	</Popover>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, Combobox, Popover, Select, TextInput } from "frappe-ui";
import { computed, nextTick, ref } from "vue";
import type { Condition } from "./filters";

type FieldOption = { label: string; value: string };

const props = defineProps<{ fields: { fieldname: string; label: string }[] }>();
const conditions = defineModel<Condition[]>({ required: true });

/** Frappe's labels for the operators a text or number field takes. */
const OPERATORS = [
	{ label: "Equals", value: "=" },
	{ label: "Not equals", value: "!=" },
	{ label: "Like", value: "like" },
	{ label: "Not like", value: "not like" },
	{ label: ">", value: ">" },
	{ label: "<", value: "<" },
];

const popover = ref<{ open: () => void } | null>(null);
const fieldOptions = computed<FieldOption[]>(() =>
	props.fields.map((field) => ({ label: field.label, value: field.fieldname })),
);

/** Picking a field adds its row, and the popover opens on it. */
const add = (option: FieldOption | null) => {
	if (!option) return;
	conditions.value = [...conditions.value, [option.value, "=", ""]];
	nextTick(() => popover.value?.open());
};

const set = (index: number, part: 0 | 1 | 2, value: string) => {
	conditions.value = conditions.value.map((condition, at) => {
		if (at !== index) return condition;
		const next = [...condition] as Condition;
		next[part] = value;
		return next;
	});
};

const remove = (index: number) => (conditions.value = conditions.value.filter((_, at) => at !== index));

const clearAll = (close: () => void) => {
	conditions.value = [];
	close();
};
</script>
