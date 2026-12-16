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
- **Send by email** from the letter: the letter is marked **Sent**. If it was already delivered another way, that
  delivery record is kept.
- **Mark as Sent**, **Attach Signed Copy** and **Archive** are open to Correspondence Users on approved letters.
- Every approved letter prints a QR code. It opens the page `/letter_verify`, which shows only the letter number,
  date, recipient, issuer and whether the letter is valid or was cancelled. The QR carries a random code, not the
  letter number.

## Incoming letters and replies

- Register the sender's number and date. Tick **Reply Required** and set the date a reply is due: a reminder goes to
  the letter's owner and the Correspondence Managers two days before that date and again the day after it. The
  reminders are the standard Notifications "Incoming Letter Reply Due Soon" and "Incoming Letter Reply Overdue",
  which you can edit or turn off.
- **Reply** creates an Outgoing Letter with "Re:" and the sender's reference. Once it is approved the incoming letter
  shows **Replied**.
- Letters can be linked to a **Project** and a **Contract**, and appear on the dashboards of the Project, Contract,
  Customer and Supplier.

## Letters that arrive by email

- When the company mailbox is set up as an incoming Email Account, the emails it receives appear under
  **Incoming Emails** in the Correspondence sidebar. Which users see them follows Frappe's own email rights.
- Open an email that is a real letter and press **Register as Incoming Letter**. A draft Incoming Letter is made with
  the sender, subject, date, text and attachments of the email, and the sender's Customer, Supplier or Employee when
  exactly one has that address. Review it, add the sender's number and submit it as usual. Pressing the button again
  opens the same letter.
- The email's PDF, or else its first attached document or image, becomes the **Scanned Letter**. Fill in **Company** and
  **From** when they are empty. Emails marked Spam or Trash are not listed.
- The email shows on the letter's timeline, and the letter shows **Source Email**.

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
