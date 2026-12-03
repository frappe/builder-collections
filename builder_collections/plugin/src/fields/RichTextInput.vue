<template>
	<div class="flex flex-col gap-1.5">
		<span class="text-xs text-ink-gray-5">{{ label }}</span>
		<Editor
			ref="richText"
			v-slot="{ editor }"
			:modelValue="modelValue"
			:extensions="[RichTextKit]"
			:editable="!disabled"
			:uploadFunction="uploadImage"
			placeholder="Write something…"
			@update:modelValue="update">
			<div class="flex flex-col rounded-4 bg-surface-gray-2" :inert="disabled">
				<EditorFixedMenu
					:editor="editor"
					:items="MENU"
					size="sm"
					class="no-scrollbar overflow-x-auto border-b border-outline-gray-1 p-1" />
				<EditorContent :editor="editor" class="min-h-32 px-3 py-2 text-ink-gray-8 [--prose-font-size:14px]" />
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
import { onMounted, ref, watch } from "vue";

/** frappe-ui's TipTap editor. The value is HTML, which a page binds as the block's inner HTML. */
const props = defineProps<{ label: string; modelValue: string | null; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

/** The editor also changes its document by itself, as it opens or at a click: ids on headings, a paragraph
 * after a last list, image sizes. Those changes are appended to a transaction that changes nothing, or stay out
 * of the undo history, and a value from outside prevents its update. The value changes only after a person's
 * edit, until a value comes from outside. */
const richText = ref<any>(null);
let hasEdit = false;
let emitted: string | null = null;
onMounted(() =>
	richText.value.editor.on("transaction", ({ transaction }: any) => {
		const isOwn = transaction.getMeta("preventUpdate") || transaction.getMeta("addToHistory") === false;
		hasEdit ||= transaction.docChanged && !isOwn;
	}),
);
const update = (value: string) => {
	if (!hasEdit) return;
	emitted = value;
	emit("update:modelValue", value);
};
watch(
	() => props.modelValue,
	(value) => {
		if (value !== emitted) hasEdit = false;
	},
);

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
