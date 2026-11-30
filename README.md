# Hudhud

Hudhud helps young people in Afghanistan find education and training opportunities. It is a small Flask website with a public catalog of programs, a form for suggesting new programs, and a feedback form.

## Features

- **Find opportunities:** search the catalog by gender, level, and language taught. Programs whose application deadline has passed are not listed.
- **Program details:** see a program and the provider or providers offering it. The official websites are also provided.
- **Submit a program:** suggest an opportunity. Submissions are reviewed by hand before anything is published.
- **Feedback:** send a message to the maintainers. Name and email are optional.

## How data is stored

The app keeps three SQLite files on Google Drive, which is the lasting copy. Render's local disk is temporary.

| File | Contents | Who can access it |
| --- | --- | --- |
| `programs.db` | Published catalog | Read by the website |
| `submissions.db` | Program submissions awaiting review | Maintainers |
| `feedback.db` | Feedback messages, which may include personal details | Authorized maintainers only |

On each save, the app downloads the latest file, applies the change, and uploads the updated file to Drive. It shows a success message only after Drive confirms the update.

This design suits low traffic and one writer. Run one Gunicorn worker with one thread. Do not edit the same database file from two places at once. The app's write lock only works within a single process.

## Run locally

1. Install the dependencies: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and fill in the values. Without `FLASK_SECRET_KEY`, the app uses a temporary random key, which is fine for local testing.
3. Create the local database files: `python initialize_databases.py`
4. Start the app: `python app.py`, then open http://127.0.0.1:5000

To test saving against your own Drive files, fill in the Google Drive settings below.

## Configuration

Settings are listed in `.env.example`. In production, the app will not start unless `FLASK_SECRET_KEY`, `GOOGLE_APPLICATION_CREDENTIALS`, and the three `FILE_ID_*` settings are set. Never commit `.env` or the service-account key file.

## Deploy on Render

1. Upload `programs.db`, `submissions.db`, and `feedback.db` to Google Drive. Share each file with the service account's email address, giving it only the access needed to read and update the file.
2. Create a Google service-account key. Add it to Render as a secret file, and set `GOOGLE_APPLICATION_CREDENTIALS` to the path Render shows.
3. Create a web service with:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app --workers 1 --threads 1`
4. Set the variables from `.env.example`, with `APP_ENV=production`.
5. Before real use, submit one program and one feedback message. Confirm both appear in Drive, restart the service, and check that the data is still there.

## Updating the catalog

Only the reviewer process publishes programs. See [Reviewer process](docs/reviewer_process.md). After a new `programs.db` is uploaded to Drive, restart the Render service. The site loads the catalog the first time it is opened after a restart, so changes may not appear until then.

## Tests

```bash
python -m unittest discover -s tests
```

These tests cover local input validation only. They do not test Render or Google Drive.

## Documentation

- [Reviewer process](docs/reviewer_process.md): reviewing submissions and publishing programs
- [Feedback data handling](docs/feedback_data_handling.md): access, retention, and cleanup of feedback
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## License

- **Code:** MIT License. See [LICENSE](LICENSE).
- **Site text and documentation:** CC BY 4.0. See [CONTENT-LICENSE.md](CONTENT-LICENSE.md).
- **Catalog data (`programs.db`):** Not covered by either license. Records come from third-party providers and are shared for information only. Check details with the provider before relying on them.
- **Third-party font:** Vazirmatn (SIL Open Font License 1.1) is loaded from Google Fonts.
