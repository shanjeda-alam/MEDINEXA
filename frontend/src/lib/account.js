"use client";

import { useState } from "react";

/** Reads #token=... once and removes it, so it does not stay in the address bar or history. */
export function takeLinkToken() {
  const token = new URLSearchParams(window.location.hash.slice(1)).get("token") || "";
  if (token) window.history.replaceState(null, "", window.location.pathname);
  return token;
}

export function useSubmit(action) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  async function run(...args) {
    setError("");
    setDone("");
    setBusy(true);
    try {
      const data = await action(...args);
      setDone(data?.message || "Saved.");
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, done, run };
}
