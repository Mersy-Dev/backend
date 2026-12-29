"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ApiError,
  getClaims,
  getEvidence,
  getReferences,
  getSession,
} from "@/services/api";
import {
  getFriendlyApiErrorMessage,
  isUnauthorizedApiError,
} from "@/lib/apiErrors";
import type {
  ClaimEvidenceOut,
  ClaimOut,
  ReferencesOut,
  SessionDetailOut,
} from "@/types/verification";

interface UseResultsDataOptions {
  id: string;
  searchHint: boolean;
  referencesHint: boolean;
}

export default function useResultsData({
  id,
  searchHint,
  referencesHint,
}: UseResultsDataOptions) {
  const router = useRouter();
  const [session, setSession] = useState<SessionDetailOut | null>(null);
  const [claims, setClaims] = useState<ClaimOut[]>([]);
  const [evidenceByClaim, setEvidenceByClaim] = useState<ClaimEvidenceOut[]>([]);
  const [referencesResponse, setReferencesResponse] =
    useState<ReferencesOut | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [areClaimsLoading, setAreClaimsLoading] = useState(false);
  const [haveClaimsLoaded, setHaveClaimsLoaded] = useState(false);
  const [haveProgressClaims, setHaveProgressClaims] = useState(false);
  const [isEvidenceLoading, setIsEvidenceLoading] = useState(false);
  const [haveEvidenceLoaded, setHaveEvidenceLoaded] = useState(false);
  const [isNotFound, setIsNotFound] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [claimsError, setClaimsError] = useState<string | null>(null);
  const [progressClaimsError, setProgressClaimsError] = useState<string | null>(
    null,
  );
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [referencesError, setReferencesError] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const [claimsRetryKey, setClaimsRetryKey] = useState(0);
  const [progressRetryKey, setProgressRetryKey] = useState(0);
  const [evidenceRetryKey, setEvidenceRetryKey] = useState(0);
  const [referencesRetryKey, setReferencesRetryKey] = useState(0);
  const [retrievalObserved, setRetrievalObserved] = useState(false);
  const [pollTimedOut, setPollTimedOut] = useState(false);
  const pollDeadline = useRef<number | null>(null);
  const referencePollDeadline = useRef<number | null>(null);
  const pollStartedAt = useRef<number | null>(null);
  const sessionId = session?.id;
  const sessionStatus = session?.status;

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      setIsLoading(true);
      setIsNotFound(false);
      setLoadError(null);
      setClaimsError(null);
      setProgressClaimsError(null);
      setEvidenceError(null);
      setReferencesError(null);
      setClaims([]);
      setEvidenceByClaim([]);
      setReferencesResponse(null);
      setAreClaimsLoading(false);
      setHaveClaimsLoaded(false);
      setHaveProgressClaims(false);
      setHaveEvidenceLoaded(false);
      setRetrievalObserved(false);
      setPollTimedOut(false);
      pollDeadline.current = null;
      pollStartedAt.current = null;
      setSession(null);
      try {
        const result = await getSession(id);
        if (active) {
          pollStartedAt.current = Date.now();
          pollDeadline.current =
            pollStartedAt.current +
            (searchHint || referencesHint ? 240_000 : 120_000);
          referencePollDeadline.current =
            pollStartedAt.current +
            (searchHint || referencesHint ? 240_000 : 120_000);
          setSession(result);
        }
      } catch (error: unknown) {
        if (!active) {
          return;
        }
        if (isUnauthorizedApiError(error)) {
          router.replace("/login");
        } else if (error instanceof ApiError && error.status === 404) {
          setIsNotFound(true);
        } else {
          setLoadError(
            getFriendlyApiErrorMessage(
              error,
              "We couldn’t load this verification. Please try again.",
            ),
          );
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    });

    return () => {
      active = false;
    };
  }, [id, referencesHint, retryKey, router, searchHint]);

  useEffect(() => {
    if (!sessionId) {
      return;
    }

    let active = true;
    let requestInFlight = false;
    let stopped = false;
    let intervalId: number | null = null;
    let timeoutId: number | null = null;
    const stopPolling = () => {
      stopped = true;
      if (intervalId !== null) {
        window.clearInterval(intervalId);
      }
      if (timeoutId !== null) {
        window.clearTimeout(timeoutId);
      }
    };
    const deadline =
      referencePollDeadline.current ??
      Date.now() + (searchHint || referencesHint ? 240_000 : 120_000);
    const remainingTime = Math.max(0, deadline - Date.now());

    timeoutId = window.setTimeout(() => {
      if (active && !stopped) {
        stopPolling();
        setPollTimedOut(true);
      }
    }, remainingTime);

    const loadReferences = async () => {
      if (!active || stopped || requestInFlight) {
        return;
      }
      requestInFlight = true;
      try {
        const result = await getReferences(sessionId);
        if (!active) {
          return;
        }
        setReferencesResponse(result);
        setReferencesError(null);
        const referencesCheckFinished =
          result.references_status === "done" ||
          result.references_status === "failed";
        const sessionFinished =
          sessionStatus === "completed" || sessionStatus === "failed";
        if (
          referencesCheckFinished ||
          (sessionFinished && result.references_status === "not_requested")
        ) {
          stopPolling();
        }
      } catch (error: unknown) {
        if (!active) {
          return;
        }
        if (isUnauthorizedApiError(error)) {
          router.replace("/login");
        } else if (error instanceof ApiError && error.status === 404) {
          setIsNotFound(true);
        } else {
          setReferencesError(
            getFriendlyApiErrorMessage(
              error,
              "We couldn’t load references for this submission. Please try again.",
            ),
          );
        }
      } finally {
        requestInFlight = false;
      }
    };

    intervalId = window.setInterval(() => {
      void loadReferences();
    }, 2_000);
    void loadReferences();

    return () => {
      active = false;
      stopPolling();
    };
  }, [referencesRetryKey, referencesHint, router, searchHint, sessionId, sessionStatus]);

  useEffect(() => {
    if (
      !sessionId ||
      (sessionStatus !== "pending" && sessionStatus !== "processing")
    ) {
      return;
    }

    let active = true;
    let requestInFlight = false;
    const stopPolling = () => {
      active = false;
      window.clearInterval(intervalId);
      window.clearTimeout(timeoutId);
    };
    const remainingTime = Math.max(
      0,
      (pollDeadline.current ??
        Date.now() + (searchHint || retrievalObserved ? 240_000 : 120_000)) -
        Date.now(),
    );

    const timeoutId = window.setTimeout(() => {
      if (active) {
        stopPolling();
        setPollTimedOut(true);
      }
    }, remainingTime);

    const intervalId = window.setInterval(() => {
      if (requestInFlight || !active) {
        return;
      }
      requestInFlight = true;
      void getSession(sessionId)
        .then((result) => {
          if (!active) {
            return;
          }
          setSession(result);
          setLoadError(null);
          if (result.status !== "pending" && result.status !== "processing") {
            stopPolling();
            pollDeadline.current = null;
          }
        })
        .catch((error: unknown) => {
          if (!active) {
            return;
          }
          if (isUnauthorizedApiError(error)) {
            stopPolling();
            router.replace("/login");
          } else if (error instanceof ApiError && error.status === 404) {
            stopPolling();
            setIsNotFound(true);
          } else {
            setLoadError(
              getFriendlyApiErrorMessage(
                error,
                "We couldn’t refresh this verification. Retrying shortly.",
              ),
            );
          }
        })
        .finally(() => {
          requestInFlight = false;
        });
    }, 2_000);

    return () => {
      stopPolling();
    };
  }, [sessionId, sessionStatus, router, searchHint, retrievalObserved]);

  useEffect(() => {
    if (!sessionId || sessionStatus !== "processing") {
      return;
    }

    let active = true;
    let requestInFlight = false;
    const fetchProgressClaims = async () => {
      if (!active || requestInFlight) {
        return;
      }
      requestInFlight = true;
      try {
        const result = await getClaims(sessionId);
        if (!active) {
          return;
        }
        setClaims(result);
        setHaveProgressClaims(true);
        setProgressClaimsError(null);
        const retrievalStarted = result.some(
          (claim) => claim.status !== "extracted",
        );
        if (retrievalStarted) {
          setRetrievalObserved(true);
          if (pollStartedAt.current !== null) {
            pollDeadline.current = pollStartedAt.current + 240_000;
          }
        }
        if (searchHint || retrievalStarted) {
          setIsEvidenceLoading(true);
          try {
            const evidence = await getEvidence(sessionId);
            if (active) {
              setEvidenceByClaim(evidence);
              setHaveEvidenceLoaded(true);
              setEvidenceError(null);
            }
          } catch (error: unknown) {
            if (!active) {
              return;
            }
            if (isUnauthorizedApiError(error)) {
              router.replace("/login");
            } else if (error instanceof ApiError && error.status === 404) {
              setIsNotFound(true);
            } else {
              setEvidenceError(
                getFriendlyApiErrorMessage(
                  error,
                  "We couldn’t load evidence for this submission. Please try again.",
                ),
              );
            }
          } finally {
            if (active) {
              setIsEvidenceLoading(false);
            }
          }
        }
      } catch (error: unknown) {
        if (!active) {
          return;
        }
        if (isUnauthorizedApiError(error)) {
          router.replace("/login");
        } else if (error instanceof ApiError && error.status === 404) {
          setIsNotFound(true);
        } else {
          setProgressClaimsError(
            getFriendlyApiErrorMessage(
              error,
              "We couldn’t refresh retrieval progress. Retrying shortly.",
            ),
          );
        }
      } finally {
        requestInFlight = false;
      }
    };

    void fetchProgressClaims();
    const intervalId = window.setInterval(() => {
      void fetchProgressClaims();
    }, 2_000);
    return () => {
      active = false;
      window.clearInterval(intervalId);
    };
  }, [sessionId, sessionStatus, progressRetryKey, router, searchHint]);

  useEffect(() => {
    if (!sessionId || sessionStatus !== "completed") {
      return;
    }

    let active = true;
    void Promise.resolve().then(async () => {
      if (!active) {
        return;
      }
      setAreClaimsLoading(true);
      setClaimsError(null);
      try {
        const result = await getClaims(sessionId);
        if (active) {
          setClaims(result);
          setHaveClaimsLoaded(true);
        }
      } catch (error: unknown) {
        if (!active) {
          return;
        }
        if (isUnauthorizedApiError(error)) {
          router.replace("/login");
        } else if (error instanceof ApiError && error.status === 404) {
          setIsNotFound(true);
        } else {
          setClaimsError(
            getFriendlyApiErrorMessage(
              error,
              "We couldn’t load the extracted claims. Please try again.",
            ),
          );
        }
      } finally {
        if (active) {
          setAreClaimsLoading(false);
        }
      }
    });

    return () => {
      active = false;
    };
  }, [sessionId, sessionStatus, claimsRetryKey, router]);

  useEffect(() => {
    if (!sessionId || sessionStatus !== "completed") {
      return;
    }

    let active = true;
    void Promise.resolve().then(async () => {
      if (!active) {
        return;
      }
      setIsEvidenceLoading(true);
      setHaveEvidenceLoaded(false);
      setEvidenceError(null);
      try {
        const result = await getEvidence(sessionId);
        if (active) {
          setEvidenceByClaim(result);
          setHaveEvidenceLoaded(true);
        }
      } catch (error: unknown) {
        if (!active) {
          return;
        }
        if (isUnauthorizedApiError(error)) {
          router.replace("/login");
        } else if (error instanceof ApiError && error.status === 404) {
          setIsNotFound(true);
        } else {
          setEvidenceError(
            getFriendlyApiErrorMessage(
              error,
              "We couldn’t load evidence for this submission. Please try again.",
            ),
          );
        }
      } finally {
        if (active) {
          setIsEvidenceLoading(false);
        }
      }
    });

    return () => {
      active = false;
    };
  }, [sessionId, sessionStatus, evidenceRetryKey, router]);

  return {
    session,
    claims,
    evidenceByClaim,
    referencesResponse,
    isLoading,
    areClaimsLoading,
    haveClaimsLoaded,
    haveProgressClaims,
    isEvidenceLoading,
    haveEvidenceLoaded,
    isNotFound,
    loadError,
    claimsError,
    progressClaimsError,
    evidenceError,
    referencesError,
    retrievalObserved,
    pollTimedOut,
    retrySession: () => setRetryKey((current) => current + 1),
    retryClaims: () => setClaimsRetryKey((current) => current + 1),
    retryProgress: () => setProgressRetryKey((current) => current + 1),
    retryEvidence: () => setEvidenceRetryKey((current) => current + 1),
    retryReferences: () => setReferencesRetryKey((current) => current + 1),
  };
}
