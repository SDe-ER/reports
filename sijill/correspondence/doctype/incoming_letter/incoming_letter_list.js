// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

frappe.listview_settings["Incoming Letter"] = {
	add_fields: ["status", "registration_no", "reply_required", "reply_due_date"],
	get_indicator(doc) {
		if (
			doc.status === "Received" &&
			doc.reply_required &&
			doc.reply_due_date &&
			doc.reply_due_date < frappe.datetime.get_today()
		) {
			return [__("Reply Overdue"), "red", "status,=,Received|reply_due_date,<,Today"];
		}
		const colors = { Draft: "red", Received: "orange", Replied: "green", Closed: "blue", Cancelled: "grey" };
		return [__(doc.status, null, "Incoming Letter"), colors[doc.status] || "grey", "status,=," + doc.status];
	},
};
