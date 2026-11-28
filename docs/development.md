# Development

Run the commands from the bench root, unless a step names another folder.

## Requirements

- A bench with `frappe` and `builder`. Builder must have the plugin registries (`dashboardItems`, `blockTemplates`, `propertySections`, `toolbarItems`) and the `builder_page_data` and `builder_plugins` hooks. Builder's `develop` has all of them.
- The `collections_` tools need Builder's `plugin-agent-hooks` branch (the `builder_agent_tools` hook, `Tool.label` and `Tool.needs_approval`). Without it, the app works, and Bob has no collection tools. Bob in the dashboard also needs the dashboard chat and `notify_page_update`, which are not in Builder yet.
- `frappe` must have its `ui/` folder, because the plugin links `@framework/ui` from `apps/frappe/ui`.

## Install

```bash
bench get-app https://github.com/stravo1/builder-collections --branch develop
bench --site <site> install-app builder_collections
bench build --app builder_collections
```

`bench build` runs the root `package.json` `build` script. It installs the plugin's packages and builds it into `builder_collections/public/builder_plugins/plugin`. Builder finds it through the `builder_plugins` hook. The built files are not committed.

## Tests

```bash
# Redis must be up. Check the ports, and never stop a Redis that another bench owns
nc -z 127.0.0.1 13006 && nc -z 127.0.0.1 11006

bench --site builder.test run-tests --app builder_collections
```

- 82 tests. Run them alone. A browser session that writes to the same site at the same time can deadlock them.
- Setting the access roles commits. The fixtures in `tests/fixtures.py` delete what each test made. A test that fails part way can leave `Collection Test …` collections behind.
- Builder's agent tests: `bench --site builder.test run-tests --app builder --module builder.ai.test_pending` (and `test_agent_context`, `test_session_api`, `test_page_changes`).

## Lint and format

```bash
cd apps/builder_collections
git add -A && pre-commit run --all-files   # stage new files first, so pre-commit sees them

# plugin files, with Builder's Prettier config (tabs)
npx prettier --config ../builder/frontend/.prettierrc --write builder_collections/plugin/src/<files>
```

`yarn build` in `builder_collections/plugin` runs `vue-tsc` before Vite, so a type error stops the build.

## Migrate

After a DocType or hooks change, migrate every site:

```bash
bench --site builder.test migrate && bench --site builder.localhost migrate
```

- `migrate` never drops columns or the tables of removed DocTypes. Drop them by hand, after you check that they are empty.
- Frappe caches `get_table_columns`. Check real columns with `DESCRIBE` in `bench --site <site> mariadb`.

## Run the plugin in development

```bash
# Builder's dev server, on http://builder.localhost:8080
cd apps/builder/frontend && yarn dev

# the plugin's dev server, on http://localhost:5173
cd apps/builder_collections/builder_collections/plugin && yarn dev
```

1. In Builder, open Settings, then Plugins.
2. Disable the installed Collections plugin. The dev plugin does not load while it is enabled.
3. Click "Load dev plugin" and give `http://localhost:5173`. The site must be in developer mode.
4. Open Collections in the dashboard sidebar.
5. After the session, enable the installed plugin again.

- `builderUrl` in `vite.config.ts` must be the origin of the Builder you open, or the browser blocks the plugin (CORS).
- The dev plugin is kept in sessionStorage. A tab opened with `window.open` keeps it. A link with `noopener` drops it.
- A new shared module needs both Builder's `HOST_MODULES` (`frontend/vite/hostModules.mjs`) and the SDK's `SHARED_MODULES` (`frontend/plugin-sdk/vite.js`). Restart both dev servers and hard reload. If Vite serves old pre-bundled modules, start it with `--force`.
- `yarn build` in `apps/builder/frontend` writes the import map into `builder/www/_builder.html`. Search it for a module's name to check that Builder shares it.

## Add things

| To add | Change |
| --- | --- |
| A field type | `FIELD_TYPES` in `collections/schema.py`, `FIELD_KINDS` in `plugin/src/collections.ts`, an input in `fields/FieldInput.vue`, `isShown` and `getFieldBlock` in `editor/entryBlocks.ts`, and the `FIELDS` description in `agent/tools.py` |
| A filter operator for pages | `OPERATORS` in `collections/query.py`, and the Bob tool description |
| A Bob tool | A handler in `agent/collection_tools.py` or `agent/entry_tools.py`, a `tool(...)` and a `LABELS` entry in `agent/tools.py`. If it needs approval, a `request_` function as its `needs_approval`, which returns a `PendingAction`, and its handler in `agent/actions.py` |
| An import from Builder or frappe-ui | The matching stub in `plugin/src/types/*.d.ts` |
| A screen | A branch in `CollectionsView.vue`'s path switch, and a `navigate` path |
| A request | A resource in `plugin/src/resources.ts`, with a `builder_collections` cache key |

## Ship

1. Change `frappe-builder-plugin-sdk` in `builder_collections/plugin/package.json` from `link:../../../builder/frontend/plugin-sdk` to a published version. The SDK is not on npm yet, so this waits.
2. Commit, then push `develop` to `stravo1/builder-collections`.
3. On a site: `bench update` (or `git pull` in the app), `bench --site <site> migrate`, `bench build --app builder_collections`.

`builder_collections/plugin/README.md` still describes a plugin released on its own, with npm and release tags. The app ships the plugin now, so that README needs a rewrite.

## Pitfalls

- Run one-off Python with `python3 -I`. From inside `builder_collections/`, the `collections` package hides Python's own `collections` module.
- Deleting a collection leaves its entries' files. Each File is attached to a DocType that no longer exists, and Frappe refuses to delete it until `attached_to_*` is cleared.
- In zsh, `${var}:x` needs the braces. `$var:x` reads `:x` as a modifier. Also, `path` and `status` are special variables.
