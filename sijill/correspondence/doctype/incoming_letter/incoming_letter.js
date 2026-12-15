// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

frappe.ui.form.on("Incoming Letter", {
	setup(frm) {
		frm.set_query("letter_party_type", () => ({
			filters: { name: ["in", ["Customer", "Supplier", "Employee"]] },
		}));
		frm.set_query("letter_type", () => ({ filters: { disabled: 0 } }));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 1 && !frm.doc.closed) {
			frm.add_custom_button(
				__("Reply"),
				() =>
					frappe.model.open_mapped_doc({
						method: "sijill.correspondence.doctype.incoming_letter.incoming_letter.make_reply",
						frm,
					}),
				__("Create")
			);
			frm.page.set_inner_btn_group_as_primary(__("Create"));
			frm.add_custom_button(__("Close", null, "Incoming Letter"), () => {
				frm.set_value("closed", 1);
				frm.save("Update");
			});
		}
	},

	letter_party_type(frm) {
		frm.set_value("letter_party", "");
	},

	async letter_party(frm) {
		const field = { Customer: "customer_name", Supplier: "supplier_name", Employee: "employee_name" }[
			frm.doc.letter_party_type
		];
		if (!frm.doc.letter_party || !field) return;
		const r = await frappe.db.get_value(frm.doc.letter_party_type, frm.doc.letter_party, field);
		frm.set_value("party_name", (r.message && r.message[field]) || frm.doc.letter_party);
	},
});
