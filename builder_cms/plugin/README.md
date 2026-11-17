# Builder CMS

Collections and entries for Builder pages.

This plugin is registered as `stravo1/builder-cms`. It adds two things to Builder:

- A **CMS** view in the dashboard, at `/builder/dashboard/cms`. It lists the collections,
  and edits their fields and entries.
- An **Entry Details** block template, in the CMS group of the add panel. It shows only on
  a collection's template page, and binds each block to `builder_cms.entry.<field>`.

The plugin runs inside the editor's own Vue app, with the access of the user
who opens the editor. It imports `builder`, `vue`, `pinia` and `frappe-ui` from
the editor, so the build never bundles them.

## Develop

Install the dependencies:

~~~sh
npm install
~~~

Commit the generated `package-lock.json`. The release workflow uses it for
repeatable installs.

Start the development server:

~~~sh
npm run dev
~~~

Open Builder at the URL configured in `vite.config.ts`. The site must run in
developer mode. In the **Plugins** tab, choose **Load dev plugin**, then
paste the URL printed by Vite.

## Build and package

~~~sh
npm run build
npm run package -- --tag v1.0.0
~~~

The package command writes `release/stravo1-builder-cms-1.0.0.builderplugin`.
The release directory is generated and is not committed.

## Publish

The manifest starts at version `1.0.0`. A release tag must be exactly the
manifest version with a `v` prefix.

You can publish either way:

1. Push a tag:

   ~~~sh
   git tag v1.0.0
   git push origin v1.0.0
   ~~~

2. Create a GitHub release in the repository UI with tag `v1.0.0`.

The included release workflow builds the plugin and attaches the
`.builderplugin` package. It refuses to replace an existing release asset.

For the next release, update the version in both `manifest.json` and
`package.json`, commit the change, and publish the matching tag.

## License

MIT. Copyright (c) stravo1.
