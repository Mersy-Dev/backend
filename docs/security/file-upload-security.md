# Secure Document Upload (Deferred, SEC-04)

Build only after the text pipeline works. Accepts student proposals and documents.

## Requirements
- Allow-list of types (for example `.txt`, `.docx`, `.pdf`); verify by content (magic bytes), not extension alone.
- Maximum size per file and per user; reject archives.
- Rename to random IDs; store outside any web-served directory.
- Never execute or render uploaded files; extract text in a sandboxed process with time and memory limits.
- Malware scanning (ClamAV or equivalent) before processing; quarantine on detection.
- Strip active content (macros, embedded scripts, external links) during extraction.
- Extracted text goes through the same sanitising and prompt-injection rules as pasted text.
- Ownership enforced on every file access; deletion removes the file and extracted text.
- Rate-limit uploads.

## Files
`backend/app/services/file_security.py`, `backend/app/routers/uploads.py`, tests with benign files, oversized files, wrong-extension files, and the EICAR test string.
