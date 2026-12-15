# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Daily reminders for incoming letters that need a reply: once two days before the due date and once when it
passes, while the letter is still waiting for a reply. In-app notifications only, to the letter's owner and the
Correspondence Managers."""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, today

DUE_SOON_DAYS = 2
DUE_SOON = "Due Soon"
OVERDUE = "Overdue"


def send_reply_reminders():
	now = getdate(today())
	letters = frappe.get_all(
		"Incoming Letter",
		filters={
			"docstatus": 1,
			"status": "Received",
			"reply_required": 1,
			"reply_due_date": ("<=", add_days(now, DUE_SOON_DAYS)),
		},
		fields=["name", "owner", "subject", "party_name", "reply_due_date", "reminder_stage"],
	)
	managers = _managers()
	for letter in letters:
		stage = OVERDUE if getdate(letter.reply_due_date) < now else DUE_SOON
		if letter.reminder_stage == stage or (letter.reminder_stage == OVERDUE and stage == DUE_SOON):
			continue
		_notify(letter, stage, {letter.owner, *managers})
		frappe.db.set_value("Incoming Letter", letter.name, "reminder_stage", stage, update_modified=False)


def _managers():
	users = frappe.get_all(
		"Has Role", filters={"role": "Correspondence Manager", "parenttype": "User"}, pluck="parent"
	)
	return {
		user
		for user in users
		if user not in ("Administrator", "Guest") and frappe.db.get_value("User", user, "enabled")
	}


def _notify(letter, stage, users):
	if stage == OVERDUE:
		subject = _("Reply overdue: {0} from {1} was due on {2}").format(
			letter.subject, letter.party_name, frappe.utils.formatdate(letter.reply_due_date)
		)
	else:
		subject = _("Reply due on {2}: {0} from {1}").format(
			letter.subject, letter.party_name, frappe.utils.formatdate(letter.reply_due_date)
		)
	for user in users:
		if not user or user in ("Administrator", "Guest"):
			continue
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"document_type": "Incoming Letter",
				"document_name": letter.name,
				"subject": subject,
			}
		).insert(ignore_permissions=True)
