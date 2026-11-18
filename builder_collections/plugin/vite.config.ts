import frameworkUI from "@framework/ui/vite";
import vue from "@vitejs/plugin-vue";
import builderPlugin from "frappe-builder-plugin-sdk/vite";
import tailwindcss from "tailwindcss";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

export default defineConfig({
	css: { postcss: { plugins: [tailwindcss({ config: "./tailwind.config.js" })] } },
	build: { outDir: "../public/builder_plugins/plugin", emptyOutDir: true },
	resolve: {
		alias: {
			// its package points at a UMD build with core-js polyfills. The source is plain ES modules
			vuedraggable: fileURLToPath(
				new URL("./node_modules/vuedraggable/src/vuedraggable.js", import.meta.url),
			),
		},
	},
	plugins: [
		vue(),
		// the app builds Frappe's list view modules itself, from the frappe repo's source, as Builder does.
		// The field list and Frappe's column settings both drag rows, so they share one copy
		frameworkUI({ dedupe: ["vuedraggable", "sortablejs"] }),
		builderPlugin({ builderUrl: "http://builder.localhost:8080" }),
	],
});
