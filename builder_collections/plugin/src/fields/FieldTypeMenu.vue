<!-- Desk's "Add field" menu: the kinds of field, with a search box. The slot is the button that opens it. -->
<template>
	<Combobox
		:modelValue="null"
		:options="options"
		placeholder="Search field types..."
		side="bottom"
		align="start"
		@update:modelValue="(fieldtype: string | null) => fieldtype && emit('pick', fieldtype)">
		<template #trigger>
			<slot />
		</template>
	</Combobox>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Combobox } from "frappe-ui";
import { FIELD_KINDS } from "../collections";

const emit = defineEmits<{ pick: [fieldtype: string] }>();

const options = FIELD_KINDS.map((kind) => ({
	label: kind.label,
	value: kind.fieldtype,
	icon: lucideIcon(kind.icon),
}));
</script>
