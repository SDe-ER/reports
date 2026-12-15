# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe

no_cache = 1


def get_context(context):
	context.no_cache = 1
	context.title = frappe._("Client Portal")
	settings = frappe.get_cached_doc("Correspondence Settings")
	context.portal_enabled = bool(settings.portal_enabled)
	context.company_name = frappe.db.get_single_value("Global Defaults", "default_company") or ""
	if context.company_name:
		context.company_name = (
			frappe.db.get_value("Company", context.company_name, "company_name") or context.company_name
		)
	return context
