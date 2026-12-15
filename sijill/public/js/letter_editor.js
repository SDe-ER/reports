// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

// Letter editor: Frappe's Text Editor already gives headings, size, bold / italic / underline / strike, colour and
// highlight, right-to-left, lists, alignment, indent, tables and clear formatting. This adds the two controls letters
// still need, font family and line spacing, to the body editor of Outgoing Letter and Letter Template only. Both
// are stored as inline styles, so the print and the PDF show them as they are.
frappe.provide("sijill.letters");

sijill.letters.FONTS = ["Cairo", "Tajawal", "Amiri", "Arial", "Tahoma", "Times New Roman"];
sijill.letters.LINE_HEIGHTS = ["1", "1.15", "1.5", "2", "2.5"];

sijill.letters.register_formats = function (Quill) {
	if (sijill.letters._registered) return false;
	const Parchment = Quill.import("parchment");
	const LineHeight = new Parchment.StyleAttributor("lineheight", "line-height", {
		scope: Parchment.Scope.BLOCK,
		whitelist: sijill.letters.LINE_HEIGHTS,
	});
	Quill.register(LineHeight, true);
	const Font = Quill.import("attributors/style/font");
	Font.whitelist = null; // any family from the list below; stored as style="font-family: ..."
	Quill.register(Font, true);
	sijill.letters._registered = true;
	return true;
};

sijill.letters.make_select = function (label, options, on_change) {
	const $wrap = $(`<span class="ql-formats sjl-letter-tools"></span>`);
	const $select = $(`<select class="form-control input-xs sjl-select" title="${__(label)}"></select>`)
		.css({ display: "inline-block", width: "auto", height: "24px", padding: "0 6px", fontSize: "12px" })
		.append(`<option value="">${__(label)}</option>`);
	options.forEach((o) => $select.append(`<option value="${o}">${o}</option>`));
	$select.on("change", function () {
		on_change(this.value);
		this.value = "";
	});
	return $wrap.append($select);
};

sijill.letters.setup_editor = function (frm, fieldname) {
	const field = frm.fields_dict[fieldname];
	if (!field || !field.quill || field.__sjl_tools) return;
	const quill = field.quill;
	// Frappe fills the editor before this runs. On the first letter after a page load the new formats were not known
	// yet and were dropped, so load the body again.
	if (sijill.letters.register_formats(quill.constructor)) field.set_formatted_input(frm.doc[fieldname]);
	let last_range = null;
	quill.on("selection-change", (range) => {
		if (range) last_range = range;
	});
	const apply = (format, value) => {
		quill.focus();
		if (last_range) quill.setSelection(last_range);
		quill.format(format, value || false, "user");
	};
	const toolbar = quill.getModule("toolbar");
	if (!toolbar || !toolbar.container) return;
	$(toolbar.container)
		.prepend(sijill.letters.make_select("Line Spacing", sijill.letters.LINE_HEIGHTS, (v) => apply("lineheight", v)))
		.prepend(sijill.letters.make_select("Font", sijill.letters.FONTS, (v) => apply("font", v)));
	field.__sjl_tools = true;
};
