<template>
	<div class="flex flex-col gap-3">
		<div class="flex items-center justify-between gap-2">
			<span class="text-sm-semibold text-ink-gray-9">
				{{ field.fieldtype ? getFieldKind(field.fieldtype).label : "Pick a Type" }}
			</span>
			<Button
				variant="ghost"
				size="sm"
				:icon="lucideIcon('lucide-x')"
				aria-label="Close"
				@click="emit('close')" />
		</div>
		<FieldTypePicker v-if="!field.fieldtype" @pick="setType" />
		<template v-else>
			<FormControl v-model="field.label" label="Label" placeholder="Summary" autofocus />
			<FormControl
				v-if="isReference(field.fieldtype)"
				v-model="field.linksTo"
				type="select"
				label="Collection"
				:disabled="Boolean(field.fieldname)"
				:options="collectionOptions" />
			<FormControl v-model="field.reqd" type="checkbox" label="Required" />
			<FormControl
				v-if="field.fieldtype !== 'Table MultiSelect'"
				v-model="field.isQuickFilter"
				type="checkbox"
				label="Quick filter in the entries list" />
			<p v-if="field.fieldname" class="text-p-xs text-ink-gray-5">
				Pages bind to it as builder_cms.entry.{{ field.fieldname }}. Its type cannot change.
			</p>
			<ConfirmButton
				v-if="field.fieldname"
				class="self-start"
				label="Delete Field"
				icon="lucide-trash-2"
				@confirm="emit('remove')" />
			<Button
				v-else
				class="self-start"
				variant="subtle"
				size="sm"
				label="Discard"
				@click="emit('remove')" />
		</template>
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, FormControl } from "frappe-ui";
import { computed } from "vue";
import type { DraftField } from "../collectionDraft";
import { collections, getFieldKind, isReference } from "../collections";
import ConfirmButton from "../ConfirmButton.vue";
import FieldTypePicker from "./FieldTypePicker.vue";

/** One field's settings, edited in place, so the form follows each keystroke. */
const field = defineModel<DraftField>({ required: true });
const emit = defineEmits<{ close: []; remove: [] }>();

/** A reference is a quick filter by default, as the server makes it. */
const setType = (fieldtype: string) => {
	field.value.fieldtype = fieldtype;
	field.value.isQuickFilter = fieldtype === "Link";
};

const collectionOptions = computed(() =>
	collections.value.map((row) => ({ label: row.label, value: row.name })),
);
</script>
