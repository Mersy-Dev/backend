"use client";

import { useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ApiError, register } from "@/services/api";

type RegisterField = "full_name" | "email" | "password";
type RegisterErrors = Partial<Record<RegisterField, string>>;

function mapApiFieldErrors(error: ApiError): RegisterErrors {
  const fields: RegisterField[] = ["full_name", "email", "password"];
  const mapped: RegisterErrors = {};
  for (const field of fields) {
    const messages = error.fieldErrors[field];
    if (messages?.length) {
      mapped[field] = messages.join(" ");
    }
  }
  return mapped;
}

function passwordHint(password: string): string {
  if (!password) {
    return "Use 10-128 characters; a longer password is harder to guess.";
  }
  if (password.length < 10) {
    return `Use at least 10 characters (${password.length}/10).`;
  }
  if (password.length >= 14) {
    return "Good length.";
  }
  return "Meets the minimum length.";
}

export default function RegisterPage() {
  const router = useRouter();
  const emailInput = useRef<HTMLInputElement>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<RegisterErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const errors: RegisterErrors = {};
    if (fullName.length < 2) {
      errors.full_name = "Full name must be at least 2 characters.";
    } else if (fullName.length > 200) {
      errors.full_name = "Full name must be 200 characters or fewer.";
    }
    if (!email.trim() || !emailInput.current?.validity.valid) {
      errors.email = "Enter a valid email address.";
    }
    if (password.length < 10) {
      errors.password = "Password must be at least 10 characters.";
    } else if (password.length > 128) {
      errors.password = "Password must be 128 characters or fewer.";
    }

    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsSubmitting(true);
    try {
      await register({
        full_name: fullName,
        email: email.trim(),
        password,
      });
      router.replace("/login?registered=1");
    } catch (error: unknown) {
      if (error instanceof ApiError && error.status === 422) {
        const apiFieldErrors = mapApiFieldErrors(error);
        setFieldErrors(apiFieldErrors);
        if (Object.keys(apiFieldErrors).length === 0) {
          setFormError(error.message);
        }
      } else if (error instanceof ApiError && error.status === 409) {
        setFormError("Unable to register with these details");
      } else if (error instanceof ApiError && error.status === 429) {
        setFormError("Too many attempts. Please try again shortly.");
      } else {
        setFormError(
          error instanceof Error ? error.message : "Unable to register. Please try again.",
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  const fieldErrorEntries = Object.entries(fieldErrors).filter(
    (entry): entry is [RegisterField, string] => typeof entry[1] === "string",
  );

  return (
    <main className="mx-auto flex min-h-[calc(100vh-5rem)] max-w-6xl items-center justify-center px-4 py-10 sm:px-6">
      <section aria-labelledby="register-heading" className="card w-full max-w-lg p-6 sm:p-8">
        <p className="text-sm font-semibold text-indigo-700">Get started</p>
        <h1
          className="mt-2 text-2xl font-bold tracking-tight text-slate-950"
          id="register-heading"
        >
          Create your account
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Build better habits for checking AI-generated academic information.
        </p>

        {(formError || fieldErrorEntries.length > 0) && (
          <div
            aria-atomic="true"
            aria-live="assertive"
            className="mt-5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm text-rose-800"
            role="alert"
          >
            {formError && <p>{formError}</p>}
            {fieldErrorEntries.length > 0 && (
              <ul className={formError ? "mt-2 list-inside list-disc" : "list-inside list-disc"}>
                {fieldErrorEntries.map(([field, message]) => (
                  <li key={field}>
                    <a className="underline underline-offset-2" href={`#register-${field}`}>
                      {message}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        <form className="mt-6 space-y-5" noValidate onSubmit={handleSubmit}>
          <div>
            <label className="block text-sm font-medium text-slate-800" htmlFor="register-full_name">
              Full name
            </label>
            <input
              autoComplete="name"
              aria-describedby={fieldErrors.full_name ? "register-full_name-error" : undefined}
              aria-invalid={Boolean(fieldErrors.full_name)}
              className={`form-input ${fieldErrors.full_name ? "border-rose-600" : ""}`}
              id="register-full_name"
              maxLength={200}
              name="full_name"
              onChange={(event) => {
                setFullName(event.target.value);
                setFieldErrors((current) => ({ ...current, full_name: undefined }));
              }}
              required
              value={fullName}
            />
            {fieldErrors.full_name && (
              <p className="mt-1 text-sm text-rose-700" id="register-full_name-error">
                {fieldErrors.full_name}
              </p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-800" htmlFor="register-email">
              Email
            </label>
            <input
              autoComplete="email"
              aria-describedby={fieldErrors.email ? "register-email-error" : undefined}
              aria-invalid={Boolean(fieldErrors.email)}
              className={`form-input ${fieldErrors.email ? "border-rose-600" : ""}`}
              id="register-email"
              name="email"
              onChange={(event) => {
                setEmail(event.target.value);
                setFieldErrors((current) => ({ ...current, email: undefined }));
              }}
              ref={emailInput}
              required
              type="email"
              value={email}
            />
            {fieldErrors.email && (
              <p className="mt-1 text-sm text-rose-700" id="register-email-error">
                {fieldErrors.email}
              </p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-800" htmlFor="register-password">
              Password
            </label>
            <div className="mt-1 flex">
              <input
                autoComplete="new-password"
                aria-describedby="register-password-hint register-password-error"
                aria-invalid={Boolean(fieldErrors.password)}
                className={`form-input mt-0 rounded-r-none ${
                  fieldErrors.password ? "border-rose-600" : ""
                }`}
                id="register-password"
                maxLength={128}
                name="password"
                onChange={(event) => {
                  setPassword(event.target.value);
                  setFieldErrors((current) => ({ ...current, password: undefined }));
                }}
                required
                type={showPassword ? "text" : "password"}
                value={password}
              />
              <button
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                className="btn-secondary min-h-11 shrink-0 rounded-l-none border-l-0 px-3 text-sm"
                onClick={() => setShowPassword((visible) => !visible)}
                type="button"
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
            <p className="mt-1 text-sm text-slate-600" id="register-password-hint">
              {passwordHint(password)}
            </p>
            {fieldErrors.password && (
              <p className="mt-1 text-sm text-rose-700" id="register-password-error">
                {fieldErrors.password}
              </p>
            )}
          </div>

          <button className="btn-primary w-full" disabled={isSubmitting} type="submit">
            {isSubmitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Already have an account?{" "}
          <Link className="font-semibold text-indigo-700 underline-offset-4 hover:underline" href="/login">
            Log in
          </Link>
        </p>
      </section>
    </main>
  );
}
