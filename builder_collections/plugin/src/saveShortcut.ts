import { onBeforeUnmount, onMounted } from "vue";

/** Cmd+S (Ctrl+S) does what the screen's Save button does, while the button could be clicked. */
export const useSaveShortcut = (save: () => unknown, canSave: () => boolean) => {
	const onKeydown = (event: KeyboardEvent) => {
		if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "s") return;
		// the browser's "Save page as" never opens over the app
		event.preventDefault();
		if (canSave()) save();
	};
	onMounted(() => window.addEventListener("keydown", onKeydown));
	onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown));
};
