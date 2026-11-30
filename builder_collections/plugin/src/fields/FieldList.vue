<!-- A collection's fields as the entry form shows them. Click a field to edit it. Drag it by its handle to reorder it. -->
<template>
	<!-- the margin offsets a card's padding and border, so its input lines up with the page column -->
	<Draggable
		v-model="fields"
		:itemKey="(field: DraftField) => field.key"
		handle=".field-drag-handle"
		:disabled="readOnly"
		:move="canMove"
		class="-mx-[13px] flex flex-col gap-1">
		<template #item="{ element: field }">
			<div
				class="group flex flex-col gap-1.5 rounded-6 border p-3"
				:class="[
					selectedKey === field.key
						? 'border-outline-gray-4'
						: ['border-transparent', isEditable(field) && 'hover:border-outline-gray-2'],
					isEditable(field) && 'cursor-pointer',
				]"
				@click="isEditable(field) && emit('select', field.key)">
				<div class="flex h-5 items-center gap-2">
					<input
						v-if="isEditable(field)"
						:ref="(element) => setLabelInput(field.key, element)"
						v-model="field.label"
						class="min-w-0 flex-1 border-0 bg-transparent p-0 text-xs text-ink-gray-5 placeholder:italic focus:ring-0"
						:class="selectedKey !== field.key && 'placeholder:text-ink-amber-6'"
						:placeholder="
							selectedKey === field.key
								? 'Label'
								: `No Label (${getFieldKind(field.fieldtype).label})`
						" />
					<span v-else class="flex-1 truncate text-xs text-ink-gray-5">{{ field.label }}</span>
					<span v-if="field.reqd" class="text-xs text-ink-red-5">*</span>
					<component
						:is="lucideIcon('lucide-lock')"
						v-if="field.isStandard"
						class="size-3.5 text-ink-gray-4"
						aria-label="Every collection has this field" />
					<span
						v-else-if="!readOnly"
						class="field-drag-handle flex size-5 cursor-grab items-center justify-center text-ink-gray-4 group-hover:opacity-100"
						:class="selectedKey === field.key ? 'opacity-100' : 'opacity-0'"
						aria-label="Drag to reorder"
						@click.stop>
						<component :is="lucideIcon('lucide-grip-vertical')" class="size-3.5" />
					</span>
				</div>
				<div class="pointer-events-none" inert>
					<FieldInput
						:key="`${field.fieldtype}:${field.linksTo ?? ''}`"
						:field="{ ...toField(field), label: '', reqd: 0 }"
						:modelValue="null"
						disabled />
				</div>
			</div>
		</template>
	</Draggable>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { nextTick, watch } from "vue";
import Draggable from "vuedraggable";
import { toField, type DraftField } from "../collection/collectionDraft";
import { getFieldKind } from "../collections";
import FieldInput from "./FieldInput.vue";

/** A mapped collection's fields change in Desk, so its list only shows them. */
const props = defineProps<{ readOnly?: boolean; selectedKey: string }>();
const fields = defineModel<DraftField[]>({ required: true });
const emit = defineEmits<{ select: [key: string] }>();

/** Title and Slug have no settings, and stay first. */
const isEditable = (field: DraftField) => !props.readOnly && !field.isStandard;
const canMove = (event: { relatedContext: { element?: DraftField } }) =>
	!event.relatedContext.element?.isStandard;

/** A field opened with no label, such as a new one, gets the cursor in its label. */
const labelInputs = new Map<string, HTMLInputElement>();
const setLabelInput = (key: string, element: unknown) =>
	element instanceof HTMLInputElement ? labelInputs.set(key, element) : labelInputs.delete(key);
watch(
	() => props.selectedKey,
	async (key) => {
		await nextTick();
		if (!fields.value.find((field) => field.key === key)?.label) labelInputs.get(key)?.focus();
	},
);
</script>
