"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useSyncExternalStore } from "react";
import bn from "./bn.json";
import en from "./en.json";

const STORAGE_KEY = "medinexa_language";
const BENGALI = /[\u0980-\u09ff]/;
const listeners = new Set();
let current = null;

function readLanguage() {
  if (current) return current;
  try {
    current = window.localStorage.getItem(STORAGE_KEY) === "bn" ? "bn" : "en";
  } catch {
    current = "en";
  }
  return current;
}

function subscribe(listener) {
  // Keeps other open tabs in step.
  function onStorage(event) {
    if (event.key !== STORAGE_KEY) return;
    current = null;
    listener();
  }
  listeners.add(listener);
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

export function setLanguage(language) {
  current = language === "bn" ? "bn" : "en";
  try {
    window.localStorage.setItem(STORAGE_KEY, current);
  } catch {
    // Private browsing: the choice lasts until the page is closed.
  }
  listeners.forEach((listener) => listener());
}

const bengaliDigits = (value) => String(value).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);

/** The key is the English text. Unknown text is returned unchanged, so names stay as they are. */
export function translate(language, key, ...values) {
  if (typeof key !== "string") return key ?? "";
  const text = (language === "bn" ? bn[key] : en[key.normalize("NFC")]) ?? key;
  return text.replace(/\{(\d)\}/g, (_, index) => {
    const value = values[index];
    return language === "bn" && typeof value === "number" ? bengaliDigits(value) : (value ?? "");
  });
}

/** For messages from the server. In Bangla an unknown English message becomes a general one. */
export function translateMessage(language, message) {
  if (!message) return "";
  const parts = String(message).replaceAll("Value error, ", "").split("\n\n");
  const hasGuidance = parts.some((part) => BENGALI.test(part));
  return parts
    .map((part) => {
      if (language !== "bn" || part in bn || BENGALI.test(part) || hasGuidance) return translate(language, part);
      return translate(language, "Something went wrong. Please try again.");
    })
    .join("\n\n");
}

const PAGE_TITLES = {
  "Medinexa AI — Smarter Healthcare. Right When You Need It.":
    "Medinexa AI — স্মার্ট স্বাস্থ্যসেবা, ঠিক যখন আপনার প্রয়োজন।",
  "Privacy Policy — Medinexa AI": "গোপনীয়তা নীতি — Medinexa AI",
  "Terms of Use — Medinexa AI": "ব্যবহারের শর্তাবলি — Medinexa AI",
};

const I18nContext = createContext(null);

export function I18nProvider({ children }) {
  const language = useSyncExternalStore(subscribe, readLanguage, () => "en");

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.removeAttribute("data-language-pending");
  }, [language]);

  useEffect(() => {
    // Next.js writes the page title itself, sometimes after this runs, so watch for it.
    function applyTitle() {
      const pair = Object.entries(PAGE_TITLES).find((titles) => titles.includes(document.title));
      const wanted = pair?.[language === "bn" ? 1 : 0];
      if (wanted && wanted !== document.title) document.title = wanted;
    }
    applyTitle();
    const observer = new MutationObserver(applyTitle);
    observer.observe(document.head, { childList: true, subtree: true, characterData: true });
    return () => observer.disconnect();
  }, [language]);

  const t = useCallback((key, ...values) => translate(language, key, ...values), [language]);
  const te = useCallback((message) => translateMessage(language, message), [language]);
  const value = useMemo(() => ({ language, setLanguage, t, te }), [language, t, te]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const value = useContext(I18nContext);
  if (!value) throw new Error("useI18n must be used inside I18nProvider");
  return value;
}

export function T({ children }) {
  return useI18n().t(children);
}
