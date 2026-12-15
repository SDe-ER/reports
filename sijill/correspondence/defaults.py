# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Starter roles, letter types and templates. They are created once when missing and are then the site's own data:
users edit or disable them freely and later upgrades never overwrite them."""

ROLES = ("Correspondence Manager", "Correspondence User")

# (letter type, category, has amounts)
LETTER_TYPES = (
	("Letter", "General", 0),
	("Reply to Letter", "General", 0),
	("Acknowledgement", "General", 0),
	("Meeting Request", "General", 0),
	("Apology Letter", "General", 0),
	("Financial Clearance", "Financial", 1),
	("Clearance Certificate", "Financial", 1),
	("Payment Claim", "Financial", 1),
	("Warning Notice", "Notice", 0),
	("Delay Notice", "Notice", 0),
	("Suspension Notice", "Notice", 0),
	("Termination Notice", "Notice", 0),
	("Variation Order Request", "Contract", 1),
	("Extension of Time Request", "Contract", 0),
	("Handover Certificate", "Contract", 0),
	("Completion Certificate Request", "Contract", 0),
	("Quotation Cover Letter", "Contract", 1),
	("Transmittal", "Technical", 0),
	("Request for Information", "Technical", 0),
	("Bank Guarantee Release Request", "Bank", 1),
	("Bank Letter", "Bank", 0),
	("To Whom It May Concern", "HR", 0),
	("Experience Certificate", "HR", 0),
	("Salary Certificate", "HR", 1),
	("Employee Warning", "HR", 0),
)

_AR_OPEN = "<p>السادة / {{ party_name }} المحترمين</p><p>السلام عليكم ورحمة الله وبركاته، وبعد،</p>"
_AR_CLOSE = "<p>وتفضلوا بقبول فائق الاحترام والتقدير،</p>"
_EN_OPEN = "<p>Dear {{ party_name }},</p>"
_EN_CLOSE = "<p>Yours faithfully,</p>"


def _ar(*paras):
	return _AR_OPEN + "".join(f"<p>{p}</p>" for p in paras) + _AR_CLOSE


def _en(*paras):
	return _EN_OPEN + "".join(f"<p>{p}</p>" for p in paras) + _EN_CLOSE


# letter type: ((Arabic subject, Arabic body), (English subject, English body))
TEMPLATES = {
	"Letter": (
		("{{ subject }}", _ar("نود إفادتكم بأن ...")),
		("{{ subject }}", _en("We would like to inform you that ...")),
	),
	"Reply to Letter": (
		(
			"رد على خطابكم رقم {{ their_reference }}",
			_ar(
				"إشارة إلى خطابكم رقم {{ their_reference }} بتاريخ {{ their_letter_date }} بشأن {{ subject }}، "
				"نود إفادتكم بما يلي:",
				"...",
			),
		),
		(
			"Re: your letter {{ their_reference }}",
			_en(
				"With reference to your letter No. {{ their_reference }} dated {{ their_letter_date }} regarding "
				"{{ subject }}, we would like to advise the following:",
				"...",
			),
		),
	),
	"Financial Clearance": (
		(
			"مخالصة مالية نهائية",
			_ar(
				"نقر نحن {{ company }} بأننا قد استلمنا من {{ party_name }} كامل المستحقات المالية الخاصة بمشروع "
				"{{ project_name }}، وقدرها {{ paid_amount }} من أصل إجمالي {{ total_amount }}، "
				"والرصيد المتبقي {{ balance_amount }}.",
				"وبموجب هذه المخالصة تبرأ ذمة الطرفين من أي مطالبات مالية تتعلق بالمشروع المذكور حتى تاريخه "
				"{{ letter_date }}، ما لم يرد خلاف ذلك كتابةً.",
			),
		),
		(
			"Final Financial Clearance",
			_en(
				"We, {{ company }}, confirm that we have received from {{ party_name }} the amount of "
				"{{ paid_amount }} out of a total of {{ total_amount }} for the project {{ project_name }}, "
				"leaving a balance of {{ balance_amount }}.",
				"By this clearance both parties are released from any financial claims relating to the said "
				"project up to {{ letter_date }}, unless otherwise agreed in writing.",
			),
		),
	),
	"Clearance Certificate": (
		(
			"شهادة براءة ذمة",
			"<p>إلى من يهمه الأمر</p><p>تشهد {{ company }} بأن {{ party_name }} بريء الذمة تجاهها، "
			"ولا توجد عليه أي مستحقات مالية حتى تاريخ {{ letter_date }}، حيث بلغ إجمالي التعاملات "
			"{{ total_amount }} وتم سداد {{ paid_amount }} والرصيد {{ balance_amount }}.</p>"
			"<p>وقد أعطيت له هذه الشهادة بناءً على طلبه دون أدنى مسؤولية على المؤسسة.</p>",
		),
		(
			"Clearance Certificate",
			"<p>To Whom It May Concern</p><p>{{ company }} certifies that {{ party_name }} has no outstanding "
			"dues towards it as of {{ letter_date }}. Total dealings amounted to {{ total_amount }}, of which "
			"{{ paid_amount }} has been settled, leaving a balance of {{ balance_amount }}.</p>"
			"<p>This certificate is issued at their request without any liability on the company.</p>",
		),
	),
	"Payment Claim": (
		(
			"مطالبة مالية - {{ project_name }}",
			_ar(
				"نرفق لكم مطالبتنا المالية عن الأعمال المنفذة في مشروع {{ project_name }}، بإجمالي "
				"{{ total_amount }}، المسدد منها {{ paid_amount }}، والمتبقي المستحق {{ balance_amount }}.",
				"نأمل التكرم بالاطلاع والتوجيه بصرف المبلغ المستحق في أقرب وقت ممكن.",
			),
		),
		(
			"Payment Claim - {{ project_name }}",
			_en(
				"Please find our payment claim for the works carried out on {{ project_name }}: total "
				"{{ total_amount }}, paid {{ paid_amount }}, balance due {{ balance_amount }}.",
				"We kindly request you to arrange payment of the amount due at your earliest opportunity.",
			),
		),
	),
	"Warning Notice": (
		(
			"إنذار",
			_ar(
				"نود لفت انتباهكم إلى ... وذلك بالمخالفة لما تم الاتفاق عليه في مشروع {{ project_name }}.",
				"وعليه نأمل منكم المبادرة إلى معالجة ذلك خلال مدة لا تتجاوز ... أيام من تاريخه، وفي حال عدم "
				"الالتزام نحتفظ بكامل حقوقنا التعاقدية والنظامية.",
			),
		),
		(
			"Warning Notice",
			_en(
				"We draw your attention to ..., which is contrary to what was agreed for {{ project_name }}.",
				"Please remedy this within ... days of this letter. Otherwise we reserve all our contractual "
				"and legal rights.",
			),
		),
	),
	"Delay Notice": (
		(
			"إشعار تأخير - {{ project_name }}",
			_ar(
				"نحيطكم علماً بحدوث تأخير في أعمال مشروع {{ project_name }} بسبب ...",
				"ونتوقع أن يؤثر ذلك على الجدول الزمني بمدة تقديرية قدرها ...، وسنوافيكم بالمستجدات أولاً بأول.",
			),
		),
		(
			"Notice of Delay - {{ project_name }}",
			_en(
				"We hereby notify you of a delay to the works on {{ project_name }} caused by ...",
				"We expect this to affect the programme by approximately ... and will keep you informed.",
			),
		),
	),
	"Termination Notice": (
		(
			"إشعار إنهاء عقد",
			_ar(
				"بالإشارة إلى العقد المبرم بيننا بشأن مشروع {{ project_name }}، نفيدكم بإنهاء العقد اعتباراً من "
				"تاريخ ... وذلك استناداً إلى البند رقم ... من العقد.",
				"ونأمل التنسيق لتسوية المستحقات وتسليم ما يلزم.",
			),
		),
		(
			"Notice of Termination",
			_en(
				"With reference to the contract between us for {{ project_name }}, we hereby give notice of "
				"termination with effect from ..., under clause ... of the contract.",
				"We would be grateful for your cooperation in settling the accounts and handing over.",
			),
		),
	),
	"Variation Order Request": (
		(
			"طلب أمر تغيير - {{ project_name }}",
			_ar(
				"نرفق لكم طلب أمر تغيير للأعمال الإضافية التالية في مشروع {{ project_name }}: ...",
				"وتبلغ القيمة التقديرية لهذه الأعمال {{ total_amount }}، نأمل التكرم بالاعتماد.",
			),
		),
		(
			"Variation Order Request - {{ project_name }}",
			_en(
				"Please find our request for a variation order for the following additional works on "
				"{{ project_name }}: ...",
				"The estimated value of these works is {{ total_amount }}. We kindly request your approval.",
			),
		),
	),
	"Extension of Time Request": (
		(
			"طلب تمديد مدة - {{ project_name }}",
			_ar(
				"نتقدم إليكم بطلب تمديد مدة تنفيذ مشروع {{ project_name }} لمدة ... يوماً، وذلك للأسباب التالية: ...",
				"نأمل التكرم بالموافقة.",
			),
		),
		(
			"Extension of Time Request - {{ project_name }}",
			_en(
				"We request an extension of time of ... days for {{ project_name }} for the following "
				"reasons: ...",
				"We kindly request your approval.",
			),
		),
	),
	"Handover Certificate": (
		(
			"محضر استلام وتسليم",
			"<p>إنه في تاريخ {{ letter_date }} تم تسليم ... الخاصة بمشروع {{ project_name }} من {{ company }} "
			"إلى {{ party_name }}، وذلك بحالة ... ودون أي ملاحظات، ما لم تذكر أدناه:</p><p>...</p>"
			"<p>وعلى ذلك جرى التوقيع.</p>",
		),
		(
			"Handover Certificate",
			"<p>On {{ letter_date }}, ... for the project {{ project_name }} were handed over by {{ company }} to "
			"{{ party_name }} in ... condition, with no remarks other than those listed below:</p><p>...</p>"
			"<p>Signed by both parties.</p>",
		),
	),
	"Experience Certificate": (
		(
			"شهادة خبرة",
			"<p>إلى من يهمه الأمر</p><p>تشهد {{ company }} بأن السيد / {{ party_name }} قد عمل لديها بوظيفة "
			"... خلال الفترة من ... إلى ...، وقد كان طوال فترة عمله مثالاً للجدية والالتزام.</p>"
			"<p>وقد أعطيت له هذه الشهادة بناءً على طلبه دون أدنى مسؤولية على المؤسسة.</p>",
		),
		(
			"Experience Certificate",
			"<p>To Whom It May Concern</p><p>{{ company }} certifies that {{ party_name }} worked with us as ... "
			"from ... to ..., and was diligent and committed throughout.</p>"
			"<p>This certificate is issued at their request without any liability on the company.</p>",
		),
	),
	"Salary Certificate": (
		(
			"شهادة راتب",
			"<p>إلى من يهمه الأمر</p><p>تشهد {{ company }} بأن السيد / {{ party_name }} يعمل لديها بوظيفة ... "
			"منذ تاريخ ...، ويتقاضى راتباً شهرياً إجمالياً قدره {{ total_amount }}.</p>"
			"<p>وقد أعطيت له هذه الشهادة بناءً على طلبه دون أدنى مسؤولية على المؤسسة.</p>",
		),
		(
			"Salary Certificate",
			"<p>To Whom It May Concern</p><p>{{ company }} certifies that {{ party_name }} has been employed with "
			"us as ... since ..., with a total monthly salary of {{ total_amount }}.</p>"
			"<p>This certificate is issued at their request without any liability on the company.</p>",
		),
	),
	"Bank Guarantee Release Request": (
		(
			"طلب الإفراج عن الضمان البنكي",
			_ar(
				"نظراً لانتهاء أعمال مشروع {{ project_name }} وتسليمها، نأمل التكرم بالإفراج عن الضمان البنكي "
				"رقم ... بقيمة {{ total_amount }}.",
			),
		),
		(
			"Request to Release Bank Guarantee",
			_en(
				"As the works on {{ project_name }} have been completed and handed over, we kindly request the "
				"release of bank guarantee No. ... for {{ total_amount }}.",
			),
		),
	),
}
