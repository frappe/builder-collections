<template>
	<Combobox
		:modelValue="modelValue"
		:options="options"
		:placeholder="canCreate ? 'Pick or type a name' : 'Pick an entry'"
		open-on-focus
		@update:modelValue="(value: string) => emit('pick', value, false)">
		<template #item-create="{ query }">
			<span class="truncate">
				Create
				<span class="font-medium text-ink-gray-8">{{ query }}</span>
				in {{ targetLabel }}
			</span>
		</template>
	</Combobox>
</template>

<script setup lang="ts">
import { Combobox } from "frappe-ui";
import { computed } from "vue";
import type { Field } from "../collections";
import { getReferencesResource } from "../resources";

/** One entry of the field's collection for every imported entry. A typed name becomes a new entry,
 * which the import creates once, when the collection needs nothing more than a title. */
const props = defineProps<{ field: Field; modelValue: unknown; canCreate: boolean; targetLabel: string }>();
const emit = defineEmits<{ pick: [value: string, isNew: boolean] }>();

const referencesResource = getReferencesResource(props.field.links_to!);
const entries = computed(() =>
	(referencesResource.data ?? []).map((row) => ({ label: row.title || row.name, value: row.name })),
);

const options = computed(() => [
	...entries.value,
	{
		type: "custom" as const,
		key: "create",
		label: "Create",
		slot: "create",
		icon: "lucide-plus",
		condition: ({ query }: { query: string }) => {
			const name = query.trim().toLowerCase();
			return (
				props.canCreate &&
				Boolean(name) &&
				!entries.value.some((entry) => entry.label.toLowerCase() === name)
			);
		},
		onClick: ({ query }: { query: string }) => query.trim() && emit("pick", query.trim(), true),
	},
]);
</script>
