import { useEffect, useRef, useState } from "react";
import { isSaving } from "./api";
import { useOnReturn } from "./hooks";

/** The script a page loads. Its name changes with every build, so it tells versions apart. */
export const appScript = (page: string) => page.match(/\/assets\/index-[\w-]+\.js/)?.[0];

// After this long the person is already using the page
const SOON = 3000;

type Parts = {
  running: string | undefined;
  latest: () => Promise<string | undefined>;
  /** Nothing is being saved, and no message is waiting to be read. */
  quiet: () => boolean;
  reload: (version: string) => void;
  now?: () => number;
};

/** Decides when an open page may be replaced by a newer version without losing anyone's work. */
export function createUpdater({ running, latest, quiet, reload, now = Date.now }: Parts) {
  let waiting: string | undefined;
  let typed = false;
  const update = () => {
    if (waiting && !typed && quiet()) reload(waiting);
  };
  return {
    typed: () => {
      typed = true;
    },
    returned: async () => {
      const asked = now();
      const found = await latest().catch(() => undefined);
      if (!running || !found) return;
      waiting = found === running ? undefined : found;
      if (now() - asked < SOON) update();
    },
    /** Another page was opened, so the form that was typed in is gone. */
    moved: () => {
      typed = false;
      update();
    },
  };
}

const TRIED = "factory-register-updated-to";

async function latestScript(running: string | undefined) {
  const page = await fetch("/", { cache: "no-store" });
  const found = page.ok ? appScript(await page.text()) : undefined;
  // A reload on a weak signal must not end in an empty page, so the new script has to arrive first
  if (found && found !== running && !(await fetch(found)).ok) return undefined;
  return found;
}

function reloadOnce(version: string) {
  try {
    // If the same version is offered again after a reload, something else is wrong
    if (sessionStorage.getItem(TRIED) === version) return;
    sessionStorage.setItem(TRIED, version);
  } catch {
    return;
  }
  location.reload();
}

/** Phones keep the app open for days. This brings them to the newest version when someone returns. */
export function useSelfUpdate(message: string | null) {
  const shown = useRef(message);
  useEffect(() => {
    shown.current = message;
  });
  const [updater] = useState(() => {
    const running = appScript([...document.scripts].map((s) => s.src).join(" "));
    return createUpdater({
      running,
      latest: () => latestScript(running),
      quiet: () => !isSaving() && shown.current === null,
      reload: reloadOnce,
    });
  });
  useOnReturn(() => void updater.returned());
  useEffect(() => {
    document.addEventListener("input", updater.typed, true);
    document.addEventListener("change", updater.typed, true);
    window.addEventListener("hashchange", updater.moved);
    return () => {
      document.removeEventListener("input", updater.typed, true);
      document.removeEventListener("change", updater.typed, true);
      window.removeEventListener("hashchange", updater.moved);
    };
  }, [updater]);
}
