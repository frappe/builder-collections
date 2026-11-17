import { blockTemplates, dashboardItems, lucideIcon, type PluginContext } from "builder";
import type { App } from "vue";
import CMSView from "./CMSView.vue";
import { useTemplateCollection } from "./collections";
import { getEntryBlock } from "./entryBlock";
import "./index.css";

export default {
	install(_app: App, context: PluginContext) {
		dashboardItems.register({
			name: "cms",
			label: "CMS",
			icon: lucideIcon("lucide-database"),
			component: CMSView,
		});

		// a drag sets its data in dragstart, so the fields load before the template is used
		const { collection, fields } = useTemplateCollection();
		blockTemplates.register({
			name: "cms-entry-details",
			label: "Entry Details",
			category: "CMS",
			icon: lucideIcon("lucide-file-text"),
			condition: () => Boolean(collection.value) && fields.value.length > 0,
			getBlock: () => getEntryBlock(fields.value),
		});

		context.setOpenHandler(() => window.location.assign("/builder/dashboard/cms"));
	},
};
