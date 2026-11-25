app_name = "builder_collections"
app_title = "Builder Collections"
app_publisher = "stravo1"
app_description = "Content collections for Frappe Builder pages"
app_email = "mail.sntn.dev@gmail.com"
app_license = "mit"

required_apps = ["builder"]

builder_page_data = ["builder_collections.collections.page_data.get_page_data"]

# Bob, Builder's AI agent, works with collections and entries through these
builder_agent_tools = ["builder_collections.agent.tools.get_tools"]
builder_agent_context = ["builder_collections.agent.context.get_agent_context"]
builder_agent_actions = {
	"collections_change_fields": "builder_collections.agent.actions.apply_change_fields",
	"collections_delete": "builder_collections.agent.actions.apply_delete_collection",
	"collections_delete_entries": "builder_collections.agent.actions.apply_delete_entries",
	"blog_import_start": "builder_collections.agent.actions.apply_start_import",
}

# a reference's filter picker searches its own collection. TODO: move upstream, see entries_api.search_link
override_whitelisted_methods = {
	"frappe.desk.search.search_link": "builder_collections.entries_api.search_link"
}

doc_events = {
	"Builder Page": {
		"validate": "builder_collections.collections.template_page.guard_route",
		"on_trash": "builder_collections.collections.template_page.guard_delete",
	},
	"Custom DocPerm": {
		"on_update": "builder_collections.collections.access.sync_all_collections",
		"after_delete": "builder_collections.collections.access.sync_all_collections",
	},
}

# Send non-GET requests for this app's endpoints as native `application/json`
# bodies instead of form-encoded, per-key JSON-stringified values.
use_json_request_body = True

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "builder_collections",
# 		"logo": "/assets/builder_collections/logo.png",
# 		"title": "Builder Collections",
# 		"route": "/builder_collections",
# 		"has_permission": "builder_collections.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `builder_collections/dock/builder_collections/builder_collections.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/builder_collections/css/builder_collections.css"
# app_include_js = "/assets/builder_collections/js/builder_collections.js"

# include js, css files in header of web template
# web_include_css = "/assets/builder_collections/css/builder_collections.css"
# web_include_js = "/assets/builder_collections/js/builder_collections.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "builder_collections/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "builder_collections/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Setup Wizard
# ------------

# open a fresh site's setup in this app's own UI instead of the desk wizard.
# must be a non-desk route (not under /desk or /app); to customize setup within
# desk, use setup_wizard_stages / setup_wizard_complete instead.
# setup_wizard_url = "/builder_collections/setup"

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "builder_collections.utils.jinja_methods",
# 	"filters": "builder_collections.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "builder_collections.install.before_install"
# after_install = "builder_collections.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "builder_collections.uninstall.before_uninstall"
# after_uninstall = "builder_collections.uninstall.after_uninstall"

# Disable / Enable
# ----------------
# Called when this app is logically disabled or re-enabled on a site,
# without uninstalling it. Use this to hide/restore fields this app adds
# to other apps' doctypes.

# before_disable = "builder_collections.uninstall.before_disable"
# after_disable = "builder_collections.uninstall.after_disable"
# before_enable = "builder_collections.install.before_enable"
# after_enable = "builder_collections.install.after_enable"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "builder_collections.utils.before_app_install"
# after_app_install = "builder_collections.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "builder_collections.utils.before_app_uninstall"
# after_app_uninstall = "builder_collections.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "builder_collections.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "builder_collections.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "builder_collections.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["builder_collections.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"builder_collections.tasks.all"
# 	],
# 	"daily": [
# 		"builder_collections.tasks.daily"
# 	],
# 	"hourly": [
# 		"builder_collections.tasks.hourly"
# 	],
# 	"weekly": [
# 		"builder_collections.tasks.weekly"
# 	],
# 	"monthly": [
# 		"builder_collections.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "builder_collections.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "builder_collections.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "builder_collections.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "builder_collections.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["builder_collections.utils.before_request"]
# after_request = ["builder_collections.utils.after_request"]

# Job Events
# ----------
# before_job = ["builder_collections.utils.before_job"]
# after_job = ["builder_collections.utils.after_job"]

# after_file_upload = ["builder_collections.utils.after_file_upload"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"builder_collections.auth.validate"
# ]

# on_social_login = "builder_collections.auth.on_social_login"

# Automatically update python controller files with type annotations for this app.
export_python_type_annotations = True

# Require all whitelisted methods to have type annotations
require_type_annotated_api_methods = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

builder_plugins = ["plugin"]
