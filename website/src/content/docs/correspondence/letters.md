---
title: Letters
description: Outgoing and incoming letters, templates, approval, official numbers, QR verification and the portal.
sidebar:
  order: 1
---

The **Correspondence** page keeps the company's official letters: **Outgoing Letter** for letters you send and
**Incoming Letter** for letters you receive. Open it from the **Sijill** sidebar, the apps screen, or the search bar.

## Writing an outgoing letter

1. New **Outgoing Letter**: pick the company, the **Letter Type**, the language (Arabic or English) and the party.
2. Optional: pick a **Template**. Its text is copied into **Subject** and **Body**, where you can edit it. The template
   itself does not change. Until you edit the body, it is filled again when you enter the party, project or amounts.
   After that, press **Apply Template** to fill it again. You can also write the letter from scratch.
3. Format the body with the toolbar: bold, alignment, lists, tables, font and line spacing.
4. Financial letters (clearance, claims, guarantees) show **Total**, **Paid** and **Balance**. These are fields on the
   letter only. No accounting entry is made.
5. Add **References** to earlier letters. They print as "Ref:" lines with the letter number.

## Approval and the official number

| State | Who | What happens |
|---|---|---|
| Draft | Correspondence User | The letter is saved and takes its official number from the series. |
| Awaiting Approval | Correspondence User sends it | Only a Correspondence Manager can approve or reject it. |
| Rejected | Correspondence Manager | It keeps its number. It can be corrected and sent again. |
| Approved | Correspondence Manager | The letter is submitted with the same number. |
| Cancelled | Correspondence Manager | The letter keeps its number and is marked cancelled. |

The number is the letter's name, given from a standard **Naming Series** when the letter is first saved, like a
voucher book. Each series restarts every year when it contains `.YYYY.`. Set the format and the next number in
**Document Naming Settings**. Deleting a draft that is not the last one leaves its number unused. Approved and
cancelled letters cannot be deleted. Incoming letters are numbered the same way from their own series.

## Printing, sending and verifying

- The **Outgoing Letter** print format follows the letter's language and the company letter head.
- Record how the letter went out with **Mark as Sent** (by hand, courier, fax and so on).
- **Mark as Sent**, **Attach Signed Copy** and **Archive** are open to Correspondence Users on approved letters.
- Every approved letter prints a QR code. It opens the page `/letter_verify`, which shows only the letter number,
  date, recipient, issuer and whether the letter is valid or was cancelled. The QR carries a random code, not the
  letter number.

## The company stamp

- A Correspondence Manager adds the stamp image in **Correspondence Settings**, and chooses there whether new letters show
  it. A PNG with a transparent background gives the best result. The image is kept as a private file.
- The stamp is printed, 44 mm wide, only after the letter is approved; drafts and cancelled letters never show it, and
  neither does the verification page.
- The **Stamp** section of a saved letter has **Show Stamp**. The angle and the place are set automatically from the
  letter number. Tick **Manual Stamp Placement** to enter them: a positive angle turns the stamp clockwise, and positive
  shifts move it right and down. It can be changed after approval too.
- **Adjust Stamp** shows the letter's print. Drag the stamp to move it, and use the round handle or the slider to turn it.
  It works with a finger on a phone, and fills in the manual placement.
- The dialog shows the letter as one long page. Keep the stamp near the signature: what goes past the edge of the
  paper is cut off.
- In the **Outgoing Letter - SDCE** formats the stamp has its own place at the left, above its label, with the QR code at the
  right. The same angle and shifts apply, but the stamp never covers the text: a shift up stops under the last line, and a
  shift sideways stops at the margin or the QR code. **Adjust Stamp** shows the standard format, so check the PDF. This
  layout is made for a round stamp.
- Letters written before version 0.3.2, or while the Settings have no stamp image, have no stamp until a manager places it.
- A new image in the Settings replaces the stamp on all letters that show it, old ones too.
- There is one stamp for the site. With more than one company, clear **Show Stamp** on the letters of the others.
- Anyone who can print a letter can copy the picture of the stamp. The proof that a letter is genuine is its QR code.

## Incoming letters and replies

- Register the sender's number and date. Tick **Reply Required** and set the date a reply is due: a reminder goes to
  the letter's owner and the Correspondence Managers two days before that date and again the day after it. The
  reminders are the standard Notifications "Incoming Letter Reply Due Soon" and "Incoming Letter Reply Overdue",
  which you can edit or turn off.
- **Reply** creates an Outgoing Letter with "Re:" and the sender's reference. Once it is approved the incoming letter
  shows **Replied**.
- Letters can be linked to a **Project** and a **Contract**, and appear on the dashboards of the Project, Contract,
  Customer and Supplier.

## Templates and letter types

**Letter Type** is a list you can extend. **Letter Template** holds Arabic and English text with placeholders such as
`{{ party_name }}`. Only the listed placeholders work; any other code is refused. Use **Preview** to see it with the letter head, and **Duplicate** to start a new one. Each type and
language can have one default template.

## Customer and supplier portal

This is Frappe's standard portal, nothing to switch on in Sijill.

- Add the customer's or supplier's contact under **Portal Users** on the Customer or Supplier. ERPNext creates their
  website user.
- They sign in at `/login` with a password, or with a link sent to their email when **System Settings > Login with
  email link** is on.
- `/letters` lists the approved letters we sent them; each opens in the letter print. `/received-letters` lists the
  letters they sent us. Drafts and other parties' letters never show.
- Their invoices, with status and outstanding amount, are on ERPNext's own `/invoices` page.
