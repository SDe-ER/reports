// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

frappe.listview_settings["Outgoing Letter"] = {
	add_fields: ["status", "workflow_state", "letter_no"],
	get_indicator(doc) {
		if (doc.docstatus === 0 && doc.workflow_state && doc.workflow_state !== "Draft") {
			const wf = { "Awaiting Approval": "yellow", Rejected: "red" };
			return [__(doc.workflow_state), wf[doc.workflow_state] || "orange", "workflow_state,=," + doc.workflow_state];
		}
		const colors = { Draft: "red", Issued: "orange", Sent: "blue", Archived: "green", Cancelled: "grey" };
		return [__(doc.status, null, "Outgoing Letter"), colors[doc.status] || "grey", "status,=," + doc.status];
	},
};
