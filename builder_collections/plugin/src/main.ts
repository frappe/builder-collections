import { dashboardItems, lucideIcon, type PluginContext } from "builder";
import type { App } from "vue";
import { SUGGESTIONS } from "./bob";
import { registerEditorItems } from "./editor";
import CollectionsView from "./CollectionsView.vue";
import "./index.css";

export default {
	install(_app: App, context: PluginContext) {
		dashboardItems.register({
			name: "collections",
			label: "Collections",
			icon: lucideIcon("lucide-layers-2"),
			component: CollectionsView,
			suggestions: SUGGESTIONS,
		});

		registerEditorItems();

		context.setOpenHandler(() => window.location.assign("/builder/dashboard/collections"));
	},
};
