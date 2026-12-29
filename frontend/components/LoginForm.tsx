"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ApiError } from "@/services/api";
import { useAuth } from "@/components/AuthProvider";

export default function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const registered = searchParams.get("registered") === "1";
  const { login, loading: authLoading } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);

    if (!email.trim() || !password) {
      setErrorMessage("Enter your email and password.");
      return;
    }

    setIsSubmitting(true);
    try {
      await login({ email: email.trim(), password });
      router.push("/dashboard");
    } catch (error: unknown) {
      if (error instanceof ApiError && error.status === 401) {
        setErrorMessage("Invalid email or password");
      } else if (error instanceof ApiError && error.status === 429) {
        setErrorMessage("Too many attempts. Please try again shortly.");
      } else {
        setErrorMessage(
          error instanceof Error ? error.message : "Unable to log in. Please try again.",
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  const busy = isSubmitting || authLoading;

  return (
    <main className="mx-auto flex min-h-[calc(100vh-5rem)] max-w-6xl items-center justify-center px-4 py-10 sm:px-6">
      <section aria-labelledby="login-heading" className="card w-full max-w-md p-6 sm:p-8">
        <p className="text-sm font-semibold text-indigo-700">Welcome back</p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-950" id="login-heading">
          Log in to VerifAI
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Continue checking academic information against evidence.
        </p>

        {registered && (
          <p
            aria-live="polite"
            className="mt-5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2.5 text-sm text-indigo-900"
            role="status"
          >
            Account created. You can now log in.
          </p>
        )}

        {errorMessage && (
          <div
            aria-atomic="true"
            aria-live="assertive"
            className="mt-5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm text-rose-800"
            role="alert"
          >
            {errorMessage}
          </div>
        )}

        <form className="mt-6 space-y-5" noValidate onSubmit={handleSubmit}>
          <div>
            <label className="block text-sm font-medium text-slate-800" htmlFor="login-email">
              Email
            </label>
            <input
              autoComplete="email"
              className="form-input"
              id="login-email"
              name="email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-800" htmlFor="login-password">
              Password
            </label>
            <div className="mt-1 flex">
              <input
                autoComplete="current-password"
                className="form-input mt-0 rounded-r-none"
                id="login-password"
                maxLength={128}
                name="password"
                onChange={(event) => setPassword(event.target.value)}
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
          </div>

          <button className="btn-primary w-full" disabled={busy} type="submit">
            {busy ? "Logging in..." : "Log in"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Don&apos;t have an account?{" "}
          <Link className="font-semibold text-indigo-700 underline-offset-4 hover:underline" href="/register">
            Register
          </Link>
        </p>
      </section>
    </main>
  );
}
