# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe

from sijill.correspondence.verify import get_verified_letter

no_cache = 1


def get_context(context):
	context.no_cache = 1
	context.letter = get_verified_letter(frappe.form_dict.get("token"))
	context.title = frappe._("Letter Verification")
	return context
