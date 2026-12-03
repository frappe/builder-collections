import { ref } from "vue";

type PaneOptions = {
	storageKey: string;
	initial: number;
	min: number;
	/** Read when a drag starts. */
	getMax: () => number;
	/** The side of the pane its handle is on. */
	handle: "left" | "right";
};

/** The width of a pane the user resizes, kept in this browser. */
export const usePaneWidth = ({ storageKey, initial, min, getMax, handle }: PaneOptions) => {
	const width = ref(Number(localStorage.getItem(storageKey)) || initial);
	const isResizing = ref(false);

	/** The handle holds the pointer, so the drag goes on over the preview's frame. */
	const startResize = (event: PointerEvent) => {
		const target = event.currentTarget as HTMLElement;
		const [startX, startWidth, max] = [event.clientX, width.value, getMax()];
		const direction = handle === "right" ? 1 : -1;
		const move = (moved: PointerEvent) =>
			(width.value = Math.max(min, Math.min(max, startWidth + direction * (moved.clientX - startX))));
		const stop = () => {
			isResizing.value = false;
			target.removeEventListener("pointermove", move);
			localStorage.setItem(storageKey, String(width.value));
		};
		isResizing.value = true;
		target.setPointerCapture(event.pointerId);
		target.addEventListener("pointermove", move);
		target.addEventListener("lostpointercapture", stop, { once: true });
	};

	return { width, isResizing, startResize };
};
