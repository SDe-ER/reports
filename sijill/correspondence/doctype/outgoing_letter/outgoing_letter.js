// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

const PARTY_TYPES = ["Customer", "Supplier", "Employee"];
const PARTY_NAME_FIELD = { Customer: "customer_name", Supplier: "supplier_name", Employee: "employee_name" };
const METHODS = "sijill.correspondence.doctype.outgoing_letter.outgoing_letter";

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
		if (frm.doc.docstatus === 0 && frm.doc.letter_template) {
			frm.add_custom_button(__("Apply Template"), () => confirm_template(frm));
		}
		if (frm.doc.docstatus === 1 && frm.perm[0]?.write) {
			frm.add_custom_button(__("Attach Signed Copy"), () => attach_signed_copy(frm));
		}
		if (frm.doc.docstatus === 1 && frm.perm[0]?.write && frm.doc.status !== "Archived") {
			frm.add_custom_button(__("Send by Email"), () => send_email(frm));
			if (!frm.doc.sent_on) {
				frm.add_custom_button(__("Mark as Sent"), () => mark_sent(frm));
			}
			frm.add_custom_button(__("Archive", null, "Outgoing Letter"), () =>
				update_delivery(frm, "archive")
			);
		}
	},

	// a first save gives the letter its number: keep knowing that its text is untouched template text
	before_save(frm) {
		frm.__rendered_here = frm.__rendered?.docname === frm.doc.name;
	},

	after_save(frm) {
		if (frm.__rendered_here) frm.__rendered.docname = frm.doc.name;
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
		confirm_template(frm);
	},

	total_amount: set_balance,
	paid_amount: set_balance,
});

// The template is applied as soon as the letter type is chosen, before most values are entered. While nobody has
// edited its text, fill it again when one of those values changes.
const rerender = frappe.utils.debounce((frm) => {
	if (!frm.doc.letter_template || !is_untouched(frm)) return;
	apply_template(frm, is_own_subject(frm));
}, 400);
const TEMPLATE_FIELDS = [
	"company",
	"letter_date",
	"party_name",
	"attention",
	"project",
	"their_reference",
	"their_letter_date",
	"currency",
	"total_amount",
	"paid_amount",
	"signatory_name",
	"signatory_designation",
];
frappe.ui.form.on("Outgoing Letter", Object.fromEntries(TEMPLATE_FIELDS.map((f) => [f, rerender])));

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

// the body as the editor shows it, so a change of formatting counts as a change
function editor_html(frm) {
	const field = frm.fields_dict.body;
	return field && field.quill ? field.get_input_value() : frm.doc.body || "";
}

// true while the body is exactly what the template gave
function is_untouched(frm) {
	const r = frm.__rendered;
	return frm.doc.docstatus === 0 && !!r && r.docname === frm.doc.name && editor_html(frm) === r.html;
}

function is_template_subject(frm) {
	const r = frm.__rendered;
	return !!r && r.docname === frm.doc.name && !!r.subject && r.subject === frm.doc.subject;
}

// true when the user rewrote the subject that the template gave: filling the text again keeps it
function is_own_subject(frm) {
	const r = frm.__rendered;
	const subject = frm.doc.subject;
	return !!r && r.docname === frm.doc.name && !!r.subject && !!subject && r.subject !== subject;
}

function template_values(frm) {
	return JSON.stringify(TEMPLATE_FIELDS.map((f) => frm.doc[f] ?? null));
}

function confirm_template(frm) {
	if (strip_html(frm.doc.body) && !is_untouched(frm)) {
		frappe.confirm(__("Replace the subject and body with the template text?"), () => apply_template(frm));
	} else {
		apply_template(frm, is_own_subject(frm));
	}
}

async function set_default_template(frm) {
	if (!frm.doc.letter_type || !frm.doc.language || frm.doc.docstatus !== 0) return;
	if (strip_html(frm.doc.body) && !is_untouched(frm)) return;
	const { name, letter_type, language } = frm.doc;
	const r = await frappe.call({
		method: `${METHODS}.get_default_template`,
		type: "GET",
		args: { letter_type, language },
	});
	// another letter, type or language was chosen meanwhile: this answer is not for it
	if (frm.doc.name !== name || frm.doc.letter_type !== letter_type || frm.doc.language !== language) return;
	if (r.message) {
		frm.set_value("letter_template", r.message);
	} else if (is_untouched(frm)) {
		// no template for this type and language: do not leave the text of the previous one
		const own_subject = frm.__rendered.own_subject;
		const restore = is_template_subject(frm);
		frm.__rendered = null;
		if (restore) await frm.set_value("subject", own_subject || "");
		await frm.set_value("body", "");
	}
}

async function apply_template(frm, keep_subject) {
	const docname = frm.doc.name;
	const template = frm.doc.letter_template;
	const html_before = editor_html(frm);
	const values_before = template_values(frm);
	const request = (frm.__template_request = (frm.__template_request || 0) + 1);
	// a subject the template itself wrote is not the user's subject: give the template the one it started from
	const subject_before = frm.doc.subject;
	const own_subject = is_template_subject(frm) ? frm.__rendered.own_subject : subject_before;
	const r = await frappe.call({
		method: `${METHODS}.render_letter_template`,
		args: { template, letter: { ...frm.doc, subject: own_subject } },
	});
	// the user chose another letter or template, or went on typing, while the text was being filled
	if (!r.message || request !== frm.__template_request) return;
	if (frm.doc.name !== docname || frm.doc.letter_template !== template) return;
	if (editor_html(frm) !== html_before) return;
	// values changed meanwhile: fill the text with the new ones
	const new_subject = frm.doc.subject !== subject_before;
	if (new_subject || template_values(frm) !== values_before) {
		return apply_template(frm, keep_subject || new_subject);
	}
	const { subject, body } = r.message;
	if (subject && !keep_subject) await frm.set_value("subject", subject);
	await frm.set_value("body", body);
	frm.__rendered = { docname, own_subject, subject, html: editor_html(frm) };
}

async function update_delivery(frm, method, args) {
	await frappe.call({ method: `${METHODS}.${method}`, args: { name: frm.doc.name, ...args }, freeze: true });
	await frm.reload_doc();
}

function attach_signed_copy(frm) {
	frappe.prompt(
		{ fieldname: "file_url", fieldtype: "Attach", label: __("Signed / Stamped Copy"), reqd: 1 },
		(values) => update_delivery(frm, "attach_signed_copy", values),
		__("Attach Signed Copy"),
		__("Save")
	);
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
			d.hide();
			update_delivery(frm, "mark_sent", values);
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
		subject: `${frm.doc.subject} (${frm.doc.name})`,
		message: __("Dear {0},<br><br>Please find attached our letter No. {1}.<br><br>Regards", [
			frappe.utils.escape_html(frm.doc.party_name || ""),
			frm.doc.name,
		]),
		attach_document_print: true,
		print_format: "Outgoing Letter",
		real_name: frm.doc.party_name,
	});
}
