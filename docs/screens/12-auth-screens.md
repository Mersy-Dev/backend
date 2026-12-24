# Auth Screens (Register and Login)
**Routes:** `/register`, `/login` **Tasks:** P2-06, P2-07
**Register:** full name (2 to 200), email, password (min 10, max 128) with strength hint and show/hide toggle; show client and 422 field errors; show the generic conflict message; on success go to login with a success notice.
**Login:** email, password; generic "Invalid email or password" error; handle 429; on success use the httpOnly cookie set by `/api/session/login` and go to `/dashboard`. Never expose the token to browser JavaScript.
**Security:** autocomplete attributes set correctly; no credentials in URLs, localStorage or sessionStorage; no password or token in logs.
