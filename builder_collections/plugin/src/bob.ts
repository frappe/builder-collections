import { computed } from "vue";
import { accessResource } from "./resources";

export const canChat = computed(() => Boolean(accessResource.data?.can_chat));

/** What Bob's panel offers on Collections screens while the chat is empty. */
export const SUGGESTIONS = [
	{
		label: "Make a blog",
		prompt: "Make a Blog Posts collection with a cover image, a summary, rich text content and an author from a new Authors collection.",
	},
	{ label: "Import my blog", prompt: "Import the posts of my blog into a collection. Its address is " },
	{ label: "List the drafts", prompt: "List the entries that are not published, in every collection." },
];
