// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

const TPL = "sijill.correspondence.doctype.letter_template.letter_template";

frappe.ui.form.on("Letter Template", {
	setup(frm) {
		frm.set_query("letter_type", () => ({ filters: { disabled: 0 } }));
	},

	async refresh(frm) {
		sijill.letters.setup_editor(frm, "body");
		frm.add_custom_button(__("Preview"), () => preview(frm));
		if (!frm.is_new()) {
			frm.add_custom_button(__("Duplicate", null, "Letter Template"), () => frm.copy_doc());
		}
		await show_placeholders(frm);
	},
});

async function show_placeholders(frm) {
	const r = await frappe.call({ method: `${TPL}.get_placeholders`, type: "GET" });
	const rows = Object.entries(r.message || {})
		.map(
			([key, label]) =>
				`<tr><td><code class="sjl-ph" data-ph="${key}" style="cursor:pointer">{{ ${key} }}</code></td><td>${frappe.utils.escape_html(label)}</td></tr>`
		)
		.join("");
	const $wrap = frm.fields_dict.placeholders_help.$wrapper;
	$wrap.html(
		`<p class="text-muted small">${__(
			"Click a placeholder to copy it, then paste it into the subject or body. It is replaced by the letter's value when the template is chosen."
		)}</p><table class="table table-bordered table-sm" style="max-width:640px">${rows}</table>`
	);
	$wrap.find(".sjl-ph").on("click", function () {
		frappe.utils.copy_to_clipboard(`{{ ${$(this).data("ph")} }}`);
	});
}

function preview(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Preview"),
		size: "extra-large",
		fields: [
			{
				fieldname: "party_type",
				fieldtype: "Link",
				label: __("Party Type"),
				options: "DocType",
				get_query: () => ({ filters: { name: ["in", ["Customer", "Supplier", "Employee"]] } }),
			},
			{ fieldname: "col", fieldtype: "Column Break" },
			{ fieldname: "party", fieldtype: "Dynamic Link", label: __("Party"), options: "party_type" },
			{ fieldname: "sec", fieldtype: "Section Break" },
			{ fieldname: "html", fieldtype: "HTML" },
		],
		primary_action_label: __("Refresh"),
		primary_action: (values) => render(values),
	});
	const render = async (values) => {
		const r = await frappe.call({
			method: `${TPL}.preview`,
			args: {
				body: frm.doc.body,
				subject: frm.doc.subject,
				letter_type: frm.doc.letter_type,
				language: frm.doc.language,
				party_type: values.party_type,
				party: values.party,
			},
		});
		const $frame = $(`<iframe style="width:100%;height:70vh;border:1px solid var(--border-color)"></iframe>`);
		d.fields_dict.html.$wrapper.empty().append($frame);
		$frame[0].srcdoc = r.message || "";
	};
	d.show();
	render({});
}
