# Reviewer process

This guide covers how program submissions are reviewed and published. The review notebook, `notebooks/review_programs_colab.ipynb`, has step-by-step instructions in its own cells. Follow them in order.

## Principles

- The website never publishes submissions automatically. A program is added to the public catalog only by a reviewer.
- Publish only opportunities you have verified with the provider's official source. Duplicate checks are prompts, not proof.
- Use your own Google account in Colab. Do not use or upload a service-account key.
- Work on one review or publish session at a time. SQLite files are replaced as a whole, so two publishers can overwrite each other's changes.
- Do not edit `submissions.db`. The notebook reads it and never changes it.
- Do not open `feedback.db`. It is not needed for review.

## Setup

1. Keep `programs.db` and `submissions.db` in a shared Google Drive folder. Do not put `feedback.db` there.
2. Give reviewers edit access to that folder. This is separate from the website's service-account access, which the README describes. Only the publisher replaces `programs.db`.
3. If the notebook reports a missing table, stop and ask a maintainer. Do not repair the live files in Colab.

## Review workflow

1. Open one submission and check it against the provider's official source.
2. Correct a detail only when the official source confirms the correction. The notebook logs each correction with your name. Enter the application deadline as a date and time in UTC (for example 2026-05-31T23:59:00Z).
3. Check every provider against the existing catalog. A program can have more than one provider, and duplicates should be avoided.
4. Run the notebook's checks, and fix any blocking issues before deciding.
5. Record one decision:
   - **HOLD** if information is missing or uncertain. The submission stays on the waiting list.
   - **REJECT** if the opportunity is unsuitable. Give a short reason.
   - **APPROVE** only after verification. Nothing is published until the publish step succeeds.
6. For an approved submission, publish it. Select at least one language, match or add each provider, and confirm the summary the notebook shows before publishing.

A submission is closed only when its latest log entry is PUBLISHED or REJECTED. Submissions on HOLD stay visible so they can be revisited.

## Recovery

- Before publishing, the notebook saves a dated backup of `programs.db`. Keep it in Drive.
- If a copy or integrity check fails, stop. Check the backup, restore it only if needed, and then try again.
- If a published record is wrong, restore the backup and verify it before the app restarts.
- After a review batch, restart the Render service. The running site may keep its old copy until it restarts.

## Limits

The notebook checks required details, date format and expiry, link format, possible duplicate programs and providers, and database integrity. It does not test linked websites, verify program details, or restart Render. The reviewer must still confirm that the opportunity is genuine, its terms, and its relevance.

Clear the notebook's outputs before sharing it. See [CONTRIBUTING](../CONTRIBUTING.md) for what must never be committed.
