<template>
	<!-- Builder's image picker, from its background and image options, with Remove in place of reset -->
	<div class="flex flex-col gap-1.5" :class="{ 'pointer-events-none opacity-60': disabled }">
		<span class="text-xs text-ink-gray-5">{{ label }}</span>
		<div @dragover.prevent="isOver = true" @dragleave="leave" @drop.prevent="drop">
			<img
				v-if="modelValue"
				:src="modelValue"
				alt=""
				class="max-h-72 w-full rounded-4 border border-outline-gray-2 bg-surface-gray-1 object-contain"
				:class="{ 'border-outline-gray-4': isOver }" />
			<div
				v-else
				class="flex h-40 items-center justify-center rounded-4 border border-dashed text-p-xs text-ink-gray-4 transition-colors"
				:class="
					isOver
						? 'border-outline-gray-4 bg-surface-gray-2'
						: 'border-outline-gray-2 bg-surface-gray-1'
				">
				{{ isOver ? "Drop to upload" : "No image" }}
			</div>
		</div>
		<div class="mt-0.5 flex items-center gap-1.5">
			<Button
				class="flex-1"
				variant="outline"
				:icon-left="lucideIcon('lucide-upload')"
				:label="progress !== null ? `Uploading ${progress}%` : modelValue ? 'Replace' : 'Upload'"
				:disabled="progress !== null"
				@click="select" />
			<Button
				variant="outline"
				:icon="lucideIcon('lucide-trash-2')"
				aria-label="Remove image"
				tooltip="Remove image"
				:disabled="!modelValue || progress !== null"
				@click="emit('update:modelValue', '')" />
		</div>
		<input ref="input" type="file" accept="image/*" class="hidden" @change="pick" />
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, upload } from "frappe-ui";
import { ref } from "vue";
import { showError } from "../errors";

/** One image, dropped or picked. Uploads are public files where Builder keeps its uploads. */
defineProps<{ label: string; modelValue: string | null; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const input = ref<HTMLInputElement | null>(null);
const isOver = ref(false);
const progress = ref<number | null>(null);

const select = () => input.value?.click();

const uploadImage = async (file: File) => {
	progress.value = 0;
	try {
		const uploaded = await upload(file, {
			private: false,
			folder: "Home/Builder Uploads",
			onProgress: ({ percent }: { percent: number }) => (progress.value = Math.round(percent)),
		});
		emit("update:modelValue", uploaded.file_url);
	} catch (error) {
		showError(error);
	} finally {
		progress.value = null;
	}
};

const pick = (event: Event) => {
	const target = event.target as HTMLInputElement;
	const file = target.files?.[0];
	// cleared, so picking the same file again still uploads it
	target.value = "";
	if (file) uploadImage(file);
};

const drop = (event: DragEvent) => {
	isOver.value = false;
	const file = event.dataTransfer?.files[0];
	if (!file) return;
	if (file.type.startsWith("image/")) uploadImage(file);
	else showError(new Error("Drop an image file here."));
};

// moving over the box's own children also fires dragleave, so only leaving the box counts
const leave = (event: DragEvent) => {
	const box = event.currentTarget as HTMLElement;
	if (!box.contains(event.relatedTarget as Node | null)) isOver.value = false;
};
</script>
