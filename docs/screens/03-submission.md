# Screen 3: Information Submission
**Route:** `/verify` (protected) **Task:** P2-09
**Components:** large text area with live character counter (20 to 20,000); optional title; subject dropdown (Computer Science, Medicine, Law, Engineering, Social Sciences, Education, Other); Paste and Clear buttons; Verify Information button.
**Behaviour:** disable submit when invalid; show server validation errors; handle 429 with a friendly message; on success navigate to `/results/[id]`.
**Notes:** text only for now; upload control is added with SEC-04. Text is never rendered as HTML.
**Acceptance:** the example Dartmouth paragraph can be submitted and appears in history.
