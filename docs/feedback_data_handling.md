# Feedback data handling

This guide describes how messages sent through the Hudhud feedback form are collected, stored, reviewed, and deleted. Program submissions follow the [reviewer process](reviewer_process.md) instead. The notice on the feedback page should match this guide.

## What is collected

The form requires a message. Name and email address are optional. The app also stores a record ID and the time the message was received. Please do not include sensitive personal information in a message.

## Purpose

Feedback helps us understand issues and improve Hudhud. If someone leaves contact details, a maintainer may get in touch about that message.

## Storage and access

Feedback is stored in the `tbl_feedback` table of `feedback.db` on Google Drive. Access is limited to authorized Hudhud maintainers and the service account the app uses. Maintainers should check the file's sharing settings from time to time.

## Review and resolution

Maintainers review new messages and decide how to address them. The app does not track status. The team should record each feedback ID and the date it was resolved in a restricted place agreed by the maintainers. Do not copy the message text or contact details there.

Working copies of `feedback.db` used for review contain personal information. Keep them out of shared folders and delete them when the review is finished.

Do not copy messages or contact details into public documents, program records, or shared team spaces.

## Retention

Delete a message within 30 days after its issue is resolved. A message that needs no follow-up is treated as resolved once it has been reviewed.

Deletion is manual. Use the procedure below.

## Deleting records

The app rewrites the whole database file on each save, so delete records only during a maintenance window:

1. Stop the Render service. The website is unavailable until step 6.
2. Save a dated backup of the current `feedback.db` in Drive.
3. Download the latest `feedback.db`, and identify the records past their retention period.
4. Delete only those rows from `tbl_feedback`.
5. Run `PRAGMA integrity_check` on the edited file, using any SQLite tool (for example, DB Browser for SQLite). Continue only if the result is `ok`. The app runs the same check before each save; this step covers edits made by hand.
6. Upload the file to the same Drive file, then start the service.
7. Check that the service starts and the remaining records are intact.

If the check fails or the edit goes wrong, keep the service stopped, restore the backup from step 2, and run the check on the restored file before restarting. Never restore an older copy over a newer live database, because that erases newer feedback.

Test feedback should be labelled clearly and deleted with the same procedure.
