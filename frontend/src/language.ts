import { useSyncExternalStore } from "react";
import { en, hinglish, type Texts } from "./texts";

export type Language = "hinglish" | "en";

const KEY = "factory-register-language";
const TEXTS: Record<Language, Texts> = { hinglish, en };
const listeners = new Set<() => void>();

function stored(): Language {
  try {
    return localStorage.getItem(KEY) === "en" ? "en" : "hinglish";
  } catch {
    return "hinglish";
  }
}

function markPage() {
  if (typeof document !== "undefined") document.documentElement.lang = current === "en" ? "en" : "hi-Latn";
}

let current = stored();
markPage();

export const getLanguage = () => current;

export function setLanguage(language: Language) {
  current = language;
  try {
    localStorage.setItem(KEY, language);
  } catch {
    // The choice then lasts until the page is closed
  }
  markPage();
  listeners.forEach((changed) => changed());
}

/** For code outside React. Screens use useText, which follows a switch. */
export const text = (): Texts => TEXTS[current];

const follow = (changed: () => void) => {
  listeners.add(changed);
  return () => void listeners.delete(changed);
};

export const useLanguage = () => useSyncExternalStore(follow, getLanguage, getLanguage);
export const useText = () => TEXTS[useLanguage()];
