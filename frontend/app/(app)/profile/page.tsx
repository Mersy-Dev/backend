"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import ErrorBanner from "@/components/ErrorBanner";
import { getFriendlyApiErrorMessage, isUnauthorizedApiError } from "@/lib/apiErrors";
import { ApiError, deleteAccount } from "@/services/api";
import { THIRD_PARTY_SEARCH_NOTICE } from "@/lib/thirdPartySearchNotice";
import { THIRD_PARTY_REFERENCE_NOTICE } from "@/lib/thirdPartyReferenceNotice";

export default function ProfilePage() {
  const router = useRouter();
  const { user, loading, error: authError, refreshUser, clearUser } = useAuth();
  const [confirmation, setConfirmation] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [deletionComplete, setDeletionComplete] = useState(false);
  const authUnavailable = authError instanceof ApiError && authError.kind === "network";

  useEffect(() => {
    if (!loading && !user && !authUnavailable && !deletionComplete) {
      router.replace("/login");
    }
  }, [authUnavailable, deletionComplete, loading, router, user]);

  async function handleRetryAuth() {
    setRefreshError(null);
    try {
      await refreshUser();
    } catch (error: unknown) {
      setRefreshError(
        getFriendlyApiErrorMessage(
          error,
          "Unable to load your profile. Please try again.",
        ),
      );
    }
  }

  async function handleDeleteAccount() {
    if (confirmation !== "DELETE") {
      return;
    }

    setErrorMessage(null);
    setIsDeleting(true);
    try {
      await deleteAccount();
      setDeletionComplete(true);
      clearUser();
      router.replace("/?accountDeleted=1");
    } catch (error: unknown) {
      if (isUnauthorizedApiError(error)) {
        router.replace("/login");
      } else {
        setErrorMessage(
          getFriendlyApiErrorMessage(
            error,
            "Unable to delete your account. Please try again.",
          ),
        );
      }
    } finally {
      setIsDeleting(false);
    }
  }

  if (loading) {
    return (
      <div
        aria-label="Loading profile"
        className="mx-auto max-w-4xl animate-pulse space-y-5"
        role="status"
      >
        <div className="h-9 w-1/2 rounded bg-slate-200" />
        <div className="card h-48 bg-slate-100" />
        <div className="card h-40 bg-slate-100" />
      </div>
    );
  }

  if (!user && authUnavailable) {
    return (
      <div className="mx-auto max-w-4xl">
        <ErrorBanner
          message={
            refreshError ??
            getFriendlyApiErrorMessage(
              authError,
              "Unable to load your profile. Please try again.",
            )
          }
          onRetry={() => void handleRetryAuth()}
        />
      </div>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
          Your account
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">
          Profile
        </h1>
      </div>

      {errorMessage && <ErrorBanner message={errorMessage} />}

      <section aria-labelledby="profile-details-heading" className="card p-5 sm:p-7">
        <h2 className="text-lg font-bold text-slate-950" id="profile-details-heading">
          Account details
        </h2>
        <dl className="mt-5 grid gap-5 sm:grid-cols-2">
          <div>
            <dt className="text-sm font-medium text-slate-600">Full name</dt>
            <dd className="mt-1 break-words font-semibold text-slate-950">
              {user.full_name}
            </dd>
          </div>
          <div>
            <dt className="text-sm font-medium text-slate-600">Email</dt>
            <dd className="mt-1 break-words font-semibold text-slate-950">
              {user.email}
            </dd>
          </div>
          <div>
            <dt className="text-sm font-medium text-slate-600">Role</dt>
            <dd className="mt-1 capitalize font-semibold text-slate-950">
              {user.role}
            </dd>
          </div>
        </dl>
        <p className="mt-5 border-t border-slate-200 pt-4 text-sm leading-6 text-slate-600">
          Profile editing and password changes are coming soon.
        </p>
      </section>

      <section aria-labelledby="privacy-heading" className="card p-5 sm:p-7">
        <h2 className="text-lg font-bold text-slate-950" id="privacy-heading">
          Privacy and your data
        </h2>
        <div className="mt-3 space-y-3 text-sm leading-6 text-slate-700">
          <p>
            VerifAI stores your account details and the text you submit so you can
            access your account and saved verification history.
          </p>
          <p>
            You can delete submissions individually from History. Deleting your
            account removes your account and its saved submissions.
          </p>
          <p>{THIRD_PARTY_SEARCH_NOTICE}</p>
          <p>{THIRD_PARTY_REFERENCE_NOTICE}</p>
          <p>
            Deleting a submission or your account removes stored evidence and
            reference results from VerifAI, but not any copies held in
            third-party services’ own logs.
          </p>
        </div>
      </section>

      <section
        aria-labelledby="danger-zone-heading"
        className="rounded-2xl border border-rose-300 bg-white p-5 shadow-sm sm:p-7"
      >
        <h2 className="text-lg font-bold text-rose-900" id="danger-zone-heading">
          Danger zone
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-700">
          Deleting your account is permanent and removes your saved submissions.
        </p>
        <div className="mt-5 max-w-md">
          <label
            className="block text-sm font-semibold text-slate-800"
            htmlFor="delete-confirmation"
          >
            Type DELETE to confirm
          </label>
          <input
            autoComplete="off"
            className="form-input"
            id="delete-confirmation"
            maxLength={6}
            onChange={(event) => setConfirmation(event.target.value)}
            value={confirmation}
          />
          <p className="mt-2 text-sm text-slate-600">
            The delete button is enabled only when the text matches exactly.
          </p>
          <button
            className="btn-primary mt-4 bg-rose-700 hover:bg-rose-800 focus-visible:outline-rose-700"
            disabled={confirmation !== "DELETE" || isDeleting}
            onClick={() => void handleDeleteAccount()}
            type="button"
          >
            {isDeleting ? "Deleting account…" : "Delete account"}
          </button>
        </div>
      </section>
    </div>
  );
}
