# Data privacy and retention

Receipts are personal data. Rembly's target operating model is:

- Serve files only after an authenticated authorization check.
- Keep files in GridFS behind a `FileStorage` interface.
- Never place receipts, extracted receipt text, or model prompts in application logs.
- Apply a company retention period with an explicit deletion/retention job.
- Let an administrator export a user's data in a portable archive.
- Delete personal data when legally permitted while preserving accounting records the company must retain.

Deletion requests create an auditable workflow rather than deleting financial records blindly. When a record must be retained, the system removes or minimizes personal receipt content where permissible and records the legal-retention reason. The exact legal periods are company policy and are not prescribed by this application.

The PWA service worker does not cache API calls or receipt data. Offline caching is limited to public shell assets and public navigation.
