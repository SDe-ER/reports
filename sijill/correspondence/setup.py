# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from sijill.correspondence.defaults import LETTER_TYPES, ROLES, TEMPLATES


def make_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def make_letter_types():
	for name, category, has_amounts in LETTER_TYPES:
		if not frappe.db.exists("Letter Type", name):
			frappe.get_doc(
				{
					"doctype": "Letter Type",
					"letter_type": name,
					"category": category,
					"has_amounts": has_amounts,
				}
			).insert(ignore_permissions=True)


def make_templates():
	for letter_type, versions in TEMPLATES.items():
		if not frappe.db.exists("Letter Type", letter_type):
			continue
		for language, (subject, body) in zip(("Arabic", "English"), versions, strict=True):
			name = f"{letter_type} - {language}"
			if frappe.db.exists("Letter Template", name):
				continue
			has_default = frappe.db.exists(
				"Letter Template", {"letter_type": letter_type, "language": language, "is_default": 1}
			)
			frappe.get_doc(
				{
					"doctype": "Letter Template",
					"template_name": name,
					"letter_type": letter_type,
					"language": language,
					"is_default": 0 if has_default else 1,
					"subject": subject,
					"body": body,
				}
			).insert(ignore_permissions=True)


WORKFLOW = "Outgoing Letter Approval"
MANAGER, USER = "Correspondence Manager", "Correspondence User"
# state, docstatus, style, roles that may edit in that state
WORKFLOW_STATES = [
	("Draft", 0, "", (USER, MANAGER)),
	("Awaiting Approval", 0, "Warning", (MANAGER,)),
	("Rejected", 0, "Danger", (USER, MANAGER)),
	("Approved", 1, "Success", (USER, MANAGER)),
	("Cancelled", 2, "Inverse", (MANAGER,)),
]
# state, action, next state, role
WORKFLOW_TRANSITIONS = [
	("Draft", "Send for Approval", "Awaiting Approval", USER),
	("Draft", "Approve", "Approved", MANAGER),
	("Awaiting Approval", "Approve", "Approved", MANAGER),
	("Awaiting Approval", "Reject", "Rejected", MANAGER),
	("Rejected", "Send for Approval", "Awaiting Approval", USER),
	("Rejected", "Approve", "Approved", MANAGER),
	("Approved", "Cancel", "Cancelled", MANAGER),
]


def make_workflow():
	"""Draft -> Awaiting Approval -> Approved (submitted) or Rejected. Created once; the
	site may change it afterwards in the Workflow form."""
	if frappe.db.exists("Workflow", WORKFLOW):
		return
	for state, _docstatus, style, _roles in WORKFLOW_STATES:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc(
				{"doctype": "Workflow State", "workflow_state_name": state, "style": style}
			).insert(ignore_permissions=True)
	for _state, action, _next, _role in WORKFLOW_TRANSITIONS:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True
			)
	workflow = frappe.get_doc(
		{
			"doctype": "Workflow",
			"workflow_name": WORKFLOW,
			"document_type": "Outgoing Letter",
			"workflow_state_field": "workflow_state",
			"is_active": 1,
			"send_email_alert": 0,
			"override_status": 1,
		}
	)
	for state, docstatus, _style, roles in WORKFLOW_STATES:
		for role in roles:
			workflow.append("states", {"state": state, "doc_status": str(docstatus), "allow_edit": role})
	for state, action, next_state, role in WORKFLOW_TRANSITIONS:
		for allowed in {role, MANAGER}:
			workflow.append(
				"transitions",
				{
					"state": state,
					"action": action,
					"next_state": next_state,
					"allowed": allowed,
					"allow_self_approval": 1,
				},
			)
	workflow.insert(ignore_permissions=True)


# Reply reminders for incoming letters are standard Notifications: an in-app alert to the letter's owner and the
# Correspondence Managers two days before the reply date and again the day after it, while the letter still
# waits for a reply. Created once as ordinary (not standard) Notifications, so the site can edit or disable them.
REPLY_DUE_SOON = "Incoming Letter Reply Due Soon"
REPLY_OVERDUE = "Incoming Letter Reply Overdue"
REPLY_CONDITION = 'doc.docstatus == 1 and doc.status == "Received" and doc.reply_required'


def make_notifications():
	lang = frappe.db.get_single_value("System Settings", "language") or "en"
	due = "{{ doc.reply_due_date }}"
	subject, party = "{{ doc.subject }}", "{{ doc.party_name }}"
	for name, event, days, text in (
		(REPLY_DUE_SOON, "Days Before", 2, _("Reply due on {2}: {0} from {1}", lang=lang)),
		(REPLY_OVERDUE, "Days After", 1, _("Reply overdue: {0} from {1} was due on {2}", lang=lang)),
	):
		if frappe.db.exists("Notification", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Notification",
				"name": name,
				"subject": text.format(subject, party, due),
				"message": text.format(subject, party, due),
				"document_type": "Incoming Letter",
				"event": event,
				"date_changed": "reply_due_date",
				"days_in_advance": days,
				"channel": "System Notification",
				"condition_type": "Python",
				"condition": REPLY_CONDITION,
				"recipients": [
					{"receiver_by_document_field": "owner"},
					{"receiver_by_role": "Correspondence Manager"},
				],
				"enabled": 1,
			}
		).insert(ignore_permissions=True)


def before_install():
	make_roles()


def after_install():
	make_defaults()


def make_defaults():
	make_roles()
	make_letter_types()
	make_templates()
	make_workflow()
	make_notifications()
