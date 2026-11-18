import { dashboardItems, lucideIcon, type PluginContext } from "builder";
import type { App } from "vue";
import { registerEditorItems } from "./editor";
import CMSView from "./CMSView.vue";
import "./index.css";

export default {
	install(_app: App, context: PluginContext) {
		dashboardItems.register({
			name: "cms",
			label: "CMS",
			icon: lucideIcon("lucide-database"),
			component: CMSView,
		});

		registerEditorItems();

		context.setOpenHandler(() => window.location.assign("/builder/dashboard/cms"));
	},
};
