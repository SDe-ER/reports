// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

// A received email that is a real letter can be registered as an Incoming Letter (see
// sijill/correspondence/incoming_email.py). The server returns the letter already made from this
// email if there is one, so the button never makes a second letter.
frappe.ui.form.on("Communication", {
	refresh(frm) {
		const doc = frm.doc;
		if (
			frm.is_new() ||
			doc.communication_type !== "Communication" ||
			doc.communication_medium !== "Email" ||
			doc.sent_or_received !== "Received" ||
			!frappe.model.can_create("Incoming Letter")
		) {
			return;
		}
		frm.add_custom_button(__("Register as Incoming Letter"), () => {
			frappe
				.call({
					method: "sijill.correspondence.incoming_email.make_incoming_letter",
					args: { communication: doc.name },
					freeze: true,
				})
				.then((r) => {
					if (r.message) {
						frappe.set_route("Form", "Incoming Letter", r.message);
					}
				});
		});
	},
});
