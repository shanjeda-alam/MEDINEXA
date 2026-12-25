"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

/** What this site has switched on. null until known, and when the server cannot be reached. */
export function useSiteOptions() {
  const [options, setOptions] = useState(null);
  useEffect(() => {
    let active = true;
    apiFetch("/api/auth/options").then((data) => active && setOptions(data)).catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return options;
}
