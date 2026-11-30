<template>
	<div class="flex flex-col gap-1.5">
		<span class="text-xs text-ink-gray-5">{{ label }}</span>
		<Editor
			v-slot="{ editor }"
			:modelValue="modelValue"
			:extensions="[RichTextKit]"
			:editable="!disabled"
			:uploadFunction="uploadImage"
			placeholder="Write something…"
			@update:modelValue="(value: string) => emit('update:modelValue', value)">
			<div class="flex flex-col rounded-4 bg-surface-gray-2" :inert="disabled">
				<EditorFixedMenu
					:editor="editor"
					:items="MENU"
					size="sm"
					class="no-scrollbar overflow-x-auto border-b border-outline-gray-1 p-1" />
				<EditorContent :editor="editor" class="min-h-32 px-3 py-2 text-base text-ink-gray-8" />
			</div>
		</Editor>
	</div>
</template>

<script setup lang="ts">
import {
	Blockquote,
	Bold,
	BulletList,
	Editor,
	EditorContent,
	EditorFixedMenu,
	H2,
	H3,
	InsertImage,
	InsertLink,
	Italic,
	OrderedList,
	RichTextKit,
	Separator,
} from "frappe-ui/editor";
import { upload } from "frappe-ui";

/** frappe-ui's TipTap editor. The value is HTML, which a page binds as the block's inner HTML. */
defineProps<{ label: string; modelValue: string | null; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const MENU = [
	Bold,
	Italic,
	Separator,
	H2,
	H3,
	Separator,
	BulletList,
	OrderedList,
	Blockquote,
	Separator,
	InsertLink,
	InsertImage,
];

/** Images, picked, pasted or dropped, are public files where Builder keeps its uploads, as the image field does. */
const uploadImage = (
	file: File,
	options?: { signal?: AbortSignal; onProgress?: (progress: unknown) => void },
) => upload(file, { private: false, folder: "Home/Builder Uploads", ...options });
</script>
