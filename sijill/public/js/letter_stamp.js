// Copyright (c) 2026, SDCE and contributors
// For license information, please see license.txt

// The Adjust Stamp dialog of an Outgoing Letter: the letter's own print with the company stamp on top, to drag and turn
// with a mouse or a finger. Saving places the stamp by hand: it writes the same fields as the form (Manual Stamp
// Placement, angle and shifts), with the same signs. See sijill/correspondence/stamp.py and the print format.
frappe.provide("sijill.letters");

sijill.letters.STAMP_ROLES = ["Correspondence Manager", "System Manager"];
sijill.letters.STAMP_METHODS = "sijill.correspondence.stamp";

sijill.letters.can_place_stamp = () => frappe.user.has_role(sijill.letters.STAMP_ROLES);

sijill.letters.adjust_stamp = async function (frm) {
	if (frm.is_dirty()) {
		frappe.msgprint(__("Save the letter before you adjust its stamp."));
		return;
	}
	const r = await frappe.call({
		method: `${sijill.letters.STAMP_METHODS}.get_stamp_preview`,
		type: "GET",
		args: { name: frm.doc.name },
		freeze: true,
	});
	if (!r.message) return;
	if (!r.message.stamp) {
		const link = `<a href="/desk/correspondence-settings">${__("Correspondence Settings")}</a>`;
		frappe.msgprint(__("Add the company stamp in {0} first.", [link]));
		return;
	}
	return new sijill.letters.StampDialog(frm, r.message);
};

sijill.letters.StampDialog = class {
	constructor(frm, data) {
		this.frm = frm;
		this.data = data;
		this.PX_PER_MM = 96 / 25.4;
		this.PAGE_MM = 210;
		this.MARGIN_MM = 15; // side margins of the PDF
		this.STAMP_MM = 44; // width of the stamp in the print
		this.LIMITS = { angle: [-180, 180], shift_x: [-80, 80], shift_y: [-80, 80] };
		this.scale = 1;
		this.make();
		this.set(data.placement);
	}

	make() {
		this.dialog = new frappe.ui.Dialog({
			title: __("Adjust Stamp"),
			size: "large",
			fields: [{ fieldname: "stage", fieldtype: "HTML" }],
			primary_action_label: __("Save"),
			primary_action: () => this.save(),
		});
		this.$body = $(`
			<div class="sjl-stamp">
				<style>
					.sjl-stamp .sjl-view { height: 46vh; min-height: 220px; overflow: auto; position: relative;
						border: 1px solid var(--border-color); border-radius: var(--border-radius); background: #fff; }
					.sjl-stamp .sjl-page { position: relative; overflow: hidden; }
					.sjl-stamp iframe { border: 0; transform-origin: 0 0; pointer-events: none; position: absolute; left: 0; top: 0; }
					.sjl-stamp .sjl-mark { position: absolute; cursor: move; touch-action: none; user-select: none;
						-webkit-user-select: none; -webkit-touch-callout: none; outline: 1px dashed var(--gray-500); }
					.sjl-stamp .sjl-mark:focus { outline: 2px solid var(--primary); }
					.sjl-stamp .sjl-mark img { width: 100%; display: block; pointer-events: none; max-width: none; }
					.sjl-stamp .sjl-turn { position: absolute; left: 50%; top: -34px; width: 28px; height: 28px; margin-left: -14px;
						border-radius: 50%; background: var(--primary); border: 3px solid #fff; box-shadow: var(--shadow-sm);
						cursor: grab; touch-action: none; }
					.sjl-stamp .sjl-controls { display: grid; gap: var(--margin-sm); margin-top: var(--margin-md);
						grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); align-items: end; }
					.sjl-stamp .sjl-controls label { display: block; margin: 0; }
					.sjl-stamp input[type="range"] { width: 100%; height: 32px; }
				</style>
				<p class="text-muted small">${__("Drag the stamp to move it and use the round handle to turn it.")}</p>
				<div class="sjl-view" dir="ltr"><div class="sjl-page"></div></div>
				<div class="sjl-controls">
					<label><input type="checkbox" class="sjl-show"> ${__("Show Stamp")}</label>
					<label>${__("Stamp Angle (degrees)")}: <bdi class="sjl-angle-text"></bdi>
						<input type="range" dir="ltr" class="sjl-angle" min="-180" max="180" step="1"></label>
				</div>
			</div>`).appendTo(this.dialog.get_field("stage").$wrapper.empty());
		this.$view = this.$body.find(".sjl-view");
		this.$page = this.$body.find(".sjl-page");
		this.make_page();
		this.make_mark();
		this.bind_controls();
		this.dialog.show();
		// the dialog has no width until it is shown, and a phone can be turned
		this.observer = new ResizeObserver(() => this.layout());
		this.observer.observe(this.$view.get(0));
		this.dialog.$wrapper.one("hidden.bs.modal", () => this.observer.disconnect());
	}

	// The print, drawn at its real width on paper and scaled down. Its scripts never run: the frame does not allow any.
	make_page() {
		const rtl = frappe.utils.is_rtl();
		const css = frappe.urllib.get_base_url() + frappe.assets.bundled_asset("print.bundle.css", rtl);
		this.iframe = document.createElement("iframe");
		this.iframe.setAttribute("sandbox", "allow-same-origin");
		this.iframe.setAttribute("title", __("Outgoing Letter"));
		this.iframe.style.width = `${this.PAGE_MM}mm`;
		this.iframe.addEventListener("load", () => this.on_page_load());
		this.iframe.srcdoc = `<!DOCTYPE html><html dir="${rtl ? "rtl" : "ltr"}"><head><meta charset="utf-8">
			<link rel="stylesheet" href="${css}"><style>${this.data.style || ""}</style>
			<style>html, body { margin: 0; background: #fff; overflow: hidden; }
			body { padding: 10mm ${this.MARGIN_MM}mm 50mm; box-sizing: border-box; }</style></head>
			<body><div class="print-format">${this.data.html}</div></body></html>`;
		this.$page.append(this.iframe);
	}

	on_page_load() {
		this.loaded = true;
		this.layout();
	}

	make_mark() {
		this.$mark = $(`<div class="sjl-mark" tabindex="0" role="group"></div>`)
			.attr("aria-label", __("Company Stamp"))
			.append($("<img alt='' draggable='false'>").attr("src", this.data.stamp), `<div class="sjl-turn"></div>`)
			.hide()
			.appendTo(this.$page);
		this.track(this.$mark.get(0), (event, start) => ({
			shift_x: start.value.shift_x + (event.clientX - start.x) / this.px(),
			shift_y: start.value.shift_y + (event.clientY - start.y) / this.px(),
		}));
		this.track(this.$mark.find(".sjl-turn").get(0), (event) => {
			const page = this.$page.get(0).getBoundingClientRect();
			const mark = this.$mark.get(0); // its offsets leave the rotation out
			const x = event.clientX - page.left - mark.offsetLeft;
			const y = event.clientY - page.top - mark.offsetTop - mark.offsetHeight / 2;
			// the handle stands above the stamp
			const angle = Math.round((Math.atan2(y, x) * 180) / Math.PI + 90);
			return { angle: angle > 180 ? angle - 360 : angle };
		});
		const STEPS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
		this.$mark.on("keydown", (event) => {
			const step = STEPS[event.key];
			if (!step) return;
			event.preventDefault();
			this.set({
				shift_x: this.value.shift_x + step[0] * 0.5,
				shift_y: this.value.shift_y + step[1] * 0.5,
			});
		});
	}

	// follow one mouse button or finger from press to release
	track(element, get_change) {
		let start = null;
		element.addEventListener("pointerdown", (event) => {
			if (start || event.button) return;
			event.preventDefault();
			event.stopPropagation();
			this.$mark.trigger("focus");
			element.setPointerCapture(event.pointerId);
			start = { id: event.pointerId, x: event.clientX, y: event.clientY, value: { ...this.value } };
		});
		element.addEventListener("pointermove", (event) => {
			if (start && event.pointerId === start.id) this.set(get_change(event, start));
		});
		const stop = (event) => {
			if (start && event.pointerId === start.id) start = null;
		};
		element.addEventListener("pointerup", stop);
		element.addEventListener("pointercancel", stop);
	}

	bind_controls() {
		this.$show = this.$body.find(".sjl-show").on("change", () => this.set({ show: this.$show.prop("checked") ? 1 : 0 }));
		this.$angle = this.$body.find(".sjl-angle").on("input", () => this.set({ angle: flt(this.$angle.val()) }));
	}

	// screen pixels of one millimetre on the paper
	px() {
		return this.PX_PER_MM * this.scale;
	}

	layout() {
		const doc = this.iframe.contentDocument;
		const cells = this.loaded && doc ? doc.querySelectorAll(".cpf > .sign td") : [];
		const width = this.$view.get(0).clientWidth;
		if (!cells.length || !width) return;
		this.scale = width / (this.PAGE_MM * this.PX_PER_MM);
		const height = doc.body.scrollHeight;
		this.iframe.style.height = `${height}px`;
		this.iframe.style.transform = `scale(${this.scale})`;
		this.$page.css({ width, height: height * this.scale });
		const cell = cells[cells.length - 1].getBoundingClientRect();
		this.cell = { centre: cell.left + cell.width / 2, top: cell.top };
		this.draw();
		if (!this.scrolled) {
			this.scrolled = true;
			this.$view.scrollTop(this.cell.top * this.scale + (this.STAMP_MM * this.px() - this.$view.height()) / 2);
		}
	}

	set(change) {
		const value = { ...this.value, ...change };
		for (const [key, [low, high]] of Object.entries(this.LIMITS)) {
			value[key] = Math.round(Math.min(high, Math.max(low, flt(value[key]))) * 10) / 10;
		}
		this.value = value;
		this.draw();
	}

	draw() {
		if (!this.value) return;
		const { show, angle, shift_x, shift_y } = this.value;
		this.$show.prop("checked", !!show);
		this.$angle.val(angle);
		this.$body.find(".sjl-angle-text").text(angle);
		if (!this.cell) return;
		// as in the print: it starts 17mm + 5mm left of the middle of the cell, half its width, and 2mm above the cell
		this.$mark.toggle(!!show).css({
			left: this.cell.centre * this.scale + shift_x * this.px(),
			top: this.cell.top * this.scale + (shift_y - 2) * this.px(),
			width: this.STAMP_MM * this.px(),
			transform: `translateX(-50%) rotate(${angle}deg)`,
		});
	}

	async save() {
		this.dialog.disable_primary_action();
		try {
			await frappe.call({
				method: `${sijill.letters.STAMP_METHODS}.set_stamp_position`,
				args: { name: this.frm.doc.name, ...this.value },
				freeze: true,
			});
		} finally {
			this.dialog.enable_primary_action();
		}
		this.dialog.hide();
		await this.frm.reload_doc();
	}
};
