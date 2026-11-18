<template>
	<Dialog v-model:open="open" :title="`Edit ${doc.title || entry}`" size="2xl">
		<div v-if="isLoading" class="flex h-40 items-center justify-center">
			<LoadingIndicator class="size-5 text-ink-gray-5" />
		</div>
		<div v-else class="-mx-1 flex max-h-[60vh] flex-col gap-5 overflow-y-auto px-1 pb-1">
			<FieldInput
				v-for="field in fields"
				:key="field.fieldname"
				:field="field"
				:modelValue="doc[field.fieldname]"
				@update:modelValue="(value) => setValue(field.fieldname, value)" />
		</div>
		<template #actions>
			<div class="flex justify-end">
				<Button
					variant="solid"
					label="Save"
					:loading="isSaving"
					:disabled="isLoading"
					@click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Button, Dialog, LoadingIndicator } from "frappe-ui";
import type { Collection } from "../collections";
import { useEntryDraft } from "../entry/entryDraft";
import { useSaveShortcut } from "../saveShortcut";
import { showError } from "../errors";
import FieldInput from "../fields/FieldInput.vue";

/** The previewed entry's fields, edited where the page is designed. */
const props = defineProps<{ collection: Collection; entry: string }>();
const emit = defineEmits<{ saved: [entry: Record<string, any>] }>();
const open = defineModel<boolean>("open", { required: true });

const {
	fields,
	doc,
	isLoading,
	isSaving,
	setValue,
	save: saveDraft,
} = useEntryDraft(props.collection, props.entry);

const save = async () => {
	try {
		emit("saved", await saveDraft());
		open.value = false;
	} catch (error) {
		showError(error);
	}
};
useSaveShortcut(save, () => !isLoading.value && !isSaving.value);
</script>
