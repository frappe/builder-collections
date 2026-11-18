<template>
	<div class="flex flex-col gap-3">
		<div class="flex items-center justify-between gap-2">
			<div class="flex min-w-0 items-center gap-2">
				<component :is="lucideIcon(kind.icon)" class="size-4 shrink-0 text-ink-gray-6" />
				<span class="truncate text-sm-semibold text-ink-gray-9">{{ kind.label }}</span>
			</div>
			<Button
				variant="ghost"
				size="sm"
				:icon="lucideIcon('lucide-x')"
				aria-label="Close"
				@click="emit('close')" />
		</div>
		<FormControl v-model="field.label" label="Label" placeholder="Summary" />
		<Combobox
			v-if="isReference(field.fieldtype)"
			v-model="field.linksTo"
			label="Collection"
			placeholder="Pick a collection"
			:disabled="Boolean(field.fieldname)"
			:options="collectionOptions" />
		<FormControl v-model="field.reqd" type="checkbox" label="Required" />
		<FormControl
			v-if="field.fieldtype !== 'Table MultiSelect'"
			v-model="field.isQuickFilter"
			type="checkbox"
			label="Quick filter in the entries list" />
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
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, Combobox, FormControl } from "frappe-ui";
import { computed } from "vue";
import type { DraftField } from "../collection/collectionDraft";
import { collections, getFieldKind, isReference } from "../collections";
import ConfirmButton from "../ConfirmButton.vue";

/** One field's settings, edited in place, so the form follows each keystroke. */
const field = defineModel<DraftField>({ required: true });
const emit = defineEmits<{ close: []; remove: [] }>();

const kind = computed(() => getFieldKind(field.value.fieldtype));
const collectionOptions = computed(() =>
	collections.value.map((row) => ({ label: row.label, value: row.name })),
);
</script>
