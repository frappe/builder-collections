<!-- The kinds of field a collection can have, picked in a new field's panel -->
<template>
	<div class="grid grid-cols-2 gap-1">
		<ItemListRow
			v-for="kind in FIELD_KINDS"
			:key="kind.fieldtype"
			class="cursor-pointer transition-none hover:bg-surface-gray-2"
			role="button"
			tabindex="0"
			size="md"
			:title="kind.description"
			@click="emit('pick', kind.fieldtype)"
			@keydown.enter.self="emit('pick', kind.fieldtype)">
			<template #prefix>
				<component :is="lucideIcon(kind.icon)" class="size-4 shrink-0 text-ink-gray-6" />
			</template>
			<span class="truncate">{{ kind.label }}</span>
		</ItemListRow>
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { ItemListRow } from "frappe-ui";
import { FIELD_KINDS } from "../collections";

const emit = defineEmits<{ pick: [fieldtype: string] }>();
</script>
