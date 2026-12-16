# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from sijill.correspondence.utils import sanitize_fields


class LetterType(Document):
	def validate(self):
		sanitize_fields(self)
