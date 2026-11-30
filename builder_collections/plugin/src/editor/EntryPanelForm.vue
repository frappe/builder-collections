<template>
	<div v-if="isLoading" class="flex flex-1 items-center justify-center">
		<LoadingIndicator class="size-5 text-ink-gray-5" />
	</div>
	<template v-else>
		<div class="no-scrollbar flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-3 pb-4 pt-1">
			<FieldInput
				v-for="field in fields"
				:key="field.fieldname"
				:field="field"
				:modelValue="doc[field.fieldname]"
				@update:modelValue="(value) => setValue(field.fieldname, value)" />
		</div>
		<div class="flex shrink-0 justify-end border-t border-outline-gray-1 p-3">
			<Button variant="solid" label="Save" :loading="isSaving" :disabled="!isEdited" @click="save" />
		</div>
	</template>
</template>

<script setup lang="ts">
import { Button, LoadingIndicator, toast } from "frappe-ui";
import type { Collection } from "../collections";
import { useEntryDraft } from "../entry/entryDraft";
import { showError } from "../errors";
import FieldInput from "../fields/FieldInput.vue";

/** One entry's fields. Cmd+S stays Builder's own, which saves a version of the page. */
const props = defineProps<{ collection: Collection; entry: string }>();
const emit = defineEmits<{ saved: [entry: Record<string, any>] }>();

const {
	fields,
	doc,
	isEdited,
	isLoading,
	isSaving,
	setValue,
	save: saveDraft,
} = useEntryDraft(props.collection, props.entry);

const save = async () => {
	try {
		emit("saved", await saveDraft());
		toast.success("Saved.");
	} catch (error) {
		showError(error);
	}
};

defineExpose({ isEdited });
</script>
