// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

frappe.ui.form.on("Correspondence Settings", {
	setup(frm) {
		frm.set_query("sales_invoice_print_format", () => ({
			filters: { doc_type: "Sales Invoice", disabled: 0 },
		}));
	},
});
