// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

const PARTY_TYPES = ["Customer", "Supplier", "Employee"];
const PARTY_NAME_FIELD = { Customer: "customer_name", Supplier: "supplier_name", Employee: "employee_name" };
const RENDER = "sijill.correspondence.doctype.outgoing_letter.outgoing_letter.render_letter_template";

frappe.ui.form.on("Outgoing Letter", {
	setup(frm) {
		frm.set_query("letter_party_type", () => ({ filters: { name: ["in", PARTY_TYPES] } }));
		frm.set_query("letter_type", () => ({ filters: { disabled: 0 } }));
		frm.set_query("letter_template", () => ({
			filters: { disabled: 0, letter_type: frm.doc.letter_type || "", language: frm.doc.language },
		}));
		frm.set_query("in_reply_to", () => ({ filters: { docstatus: 1, company: frm.doc.company } }));
		frm.set_query("reference_name", "references", () => ({
			filters: { docstatus: ["!=", 2], company: frm.doc.company },
		}));
	},

	refresh(frm) {
		sijill.letters.setup_editor(frm, "body");
		if (frm.doc.docstatus === 1 && frm.doc.status !== "Archived") {
			frm.add_custom_button(__("Send by Email"), () => send_email(frm));
			if (!frm.doc.sent_on) {
				frm.add_custom_button(__("Mark as Sent"), () => mark_sent(frm));
			}
			frm.add_custom_button(__("Archive", null, "Outgoing Letter"), () => {
				frm.set_value("archived", 1);
				frm.save("Update");
			});
		}
	},

	letter_party_type(frm) {
		frm.set_value("letter_party", "");
	},

	async letter_party(frm) {
		if (!frm.doc.letter_party || !PARTY_NAME_FIELD[frm.doc.letter_party_type]) return;
		const r = await frappe.db.get_value(
			frm.doc.letter_party_type,
			frm.doc.letter_party,
			PARTY_NAME_FIELD[frm.doc.letter_party_type]
		);
		const name = r.message && r.message[PARTY_NAME_FIELD[frm.doc.letter_party_type]];
		frm.set_value("party_name", name || frm.doc.letter_party);
	},

	letter_type(frm) {
		frm.set_value("letter_template", "");
		set_default_template(frm);
	},

	language(frm) {
		frm.set_value("letter_template", "");
		set_default_template(frm);
	},

	async letter_template(frm) {
		if (!frm.doc.letter_template) return;
		const has_text = strip_html(frm.doc.body);
		const go = () => apply_template(frm);
		if (has_text) {
			frappe.confirm(__("Replace the subject and body with the template text?"), go);
		} else {
			go();
		}
	},

	total_amount: set_balance,
	paid_amount: set_balance,
});

frappe.ui.form.on("Letter Reference", {
	reference_doctype(frm, cdt, cdn) {
		frappe.model.set_value(cdt, cdn, "reference_name", "");
	},
});

function strip_html(html) {
	return $("<div>")
		.html(html || "")
		.text()
		.trim();
}

function set_balance(frm) {
	frm.set_value("balance_amount", flt(frm.doc.total_amount) - flt(frm.doc.paid_amount));
}

async function set_default_template(frm) {
	if (!frm.doc.letter_type || !frm.doc.language || frm.doc.docstatus !== 0 || strip_html(frm.doc.body)) return;
	const r = await frappe.call({
		method: "sijill.correspondence.doctype.outgoing_letter.outgoing_letter.get_default_template",
		args: { letter_type: frm.doc.letter_type, language: frm.doc.language },
	});
	if (r.message) frm.set_value("letter_template", r.message);
}

async function apply_template(frm) {
	const r = await frappe.call({
		method: RENDER,
		args: { template: frm.doc.letter_template, letter: frm.doc },
	});
	if (!r.message) return;
	if (r.message.subject) frm.set_value("subject", r.message.subject);
	frm.set_value("body", r.message.body);
}

function mark_sent(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Mark as Sent"),
		fields: [
			{
				fieldname: "sent_via",
				fieldtype: "Select",
				label: __("Sent Via"),
				options: ["Email", "WhatsApp", "By Hand", "Courier", "Fax", "Other"],
				reqd: 1,
			},
			{ fieldname: "sent_on", fieldtype: "Datetime", label: __("Sent On"), default: "now", reqd: 1 },
			{ fieldname: "received_by", fieldtype: "Data", label: __("Received By") },
		],
		primary_action_label: __("Save"),
		primary_action(values) {
			frm.set_value(values);
			frm.save("Update");
			d.hide();
		},
	});
	d.show();
}

const PARTY_EMAIL_FIELD = { Customer: "email_id", Supplier: "email_id", Employee: "prefered_email" };

// Opens Frappe's email composer with the letter's PDF (official print format) attached. Nothing is sent until the
// user presses Send in the composer; the email is logged as a Communication on the letter and the letter is then
// marked Sent (sijill.correspondence.email).
async function send_email(frm) {
	let recipients = "";
	const field = PARTY_EMAIL_FIELD[frm.doc.letter_party_type];
	if (field && frm.doc.letter_party) {
		const r = await frappe.db.get_value(frm.doc.letter_party_type, frm.doc.letter_party, field);
		recipients = (r.message && r.message[field]) || "";
	}
	new frappe.views.CommunicationComposer({
		doc: frm.doc,
		frm,
		recipients,
		subject: `${frm.doc.subject} (${frm.doc.letter_no || frm.doc.name})`,
		message: __("Dear {0},<br><br>Please find attached our letter No. {1}.<br><br>Regards", [
			frappe.utils.escape_html(frm.doc.party_name || ""),
			frm.doc.letter_no || frm.doc.name,
		]),
		attach_document_print: true,
		print_format: "Outgoing Letter",
		real_name: frm.doc.party_name,
	});
}
