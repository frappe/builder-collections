import { computed, ref, watch } from "vue";
import { accessResource } from "./resources";

const OPEN_KEY = "builder_collections:bobPanel";

/** Whether Bob's panel is open, on every Collections screen. */
export const isBobOpen = ref(localStorage.getItem(OPEN_KEY) === "open");
watch(isBobOpen, (open) => localStorage.setItem(OPEN_KEY, open ? "open" : "closed"));

export const canChat = computed(() => Boolean(accessResource.data?.can_chat));
