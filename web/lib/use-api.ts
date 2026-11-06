"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "./api";

type Result<T> = { key: string; data: T | null; error: ApiError | null };

/** Load data in the browser. Signed-in data is never rendered or cached on the server. */
export function useApi<T>(
  path: string | null,
  joinToken?: string,
  signedOutTo = "/sign-in?expired=1",
) {
  const router = useRouter();
  const [tick, setTick] = useState(0);
  const [result, setResult] = useState<Result<T> | null>(null);
  const key = `${path}#${tick}`;

  useEffect(() => {
    if (path === null) return;
    let current = true;
    api
      .get<T>(path, { joinToken })
      .then((data) => {
        if (current) setResult({ key, data, error: null });
      })
      .catch((error: ApiError) => {
        if (!current) return;
        if (error.status === 401) router.replace(signedOutTo);
        else setResult({ key, data: null, error });
      });
    return () => {
      current = false;
    };
  }, [path, joinToken, key, router, signedOutTo]);

  const reload = useCallback(() => setTick((value) => value + 1), []);
  const fresh = result?.key === key;
  return {
    data: result?.data ?? null,
    error: fresh ? (result?.error ?? null) : null,
    loading: path !== null && !fresh,
    reload,
  };
}
