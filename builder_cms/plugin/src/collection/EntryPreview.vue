<template>
	<div class="min-w-0 flex-1 overflow-y-auto px-8 py-6">
		<div class="mx-auto flex max-w-xl flex-col gap-5">
			<div class="flex flex-col gap-1">
				<span class="text-sm-medium text-ink-gray-5">Preview</span>
				<span class="text-xl-semibold text-ink-gray-9">{{ label || "New Collection" }}</span>
			</div>
			<FieldInput
				v-for="field in fields"
				:key="`${field.fieldname}:${field.links_to ?? ''}`"
				:field="field"
				:modelValue="null"
				disabled />
		</div>
	</div>
</template>

<script setup lang="ts">
import type { Field } from "../collections";
import FieldInput from "../fields/FieldInput.vue";

/** The entry editor as the fields stand now, before Save. It only shows the form, so its inputs are disabled. */
defineProps<{ label: string; fields: Field[] }>();
</script>
