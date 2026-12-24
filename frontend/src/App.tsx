import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { api, clearToken, hasToken, setSignedOutHandler } from "./api";
import { MastersContext, ReloadContext, SavedContext, type Masters } from "./hooks";
import { PersonIcon, TabIcon } from "./icons";
import { useText } from "./language";
import { labelSameNames } from "./lists";
import { allowedPage, parsePage, TAB_IDS, type Page } from "./pages";
import { Account } from "./screens/Account";
import { Login } from "./screens/Login";
import { Material } from "./screens/Material";
import { Production } from "./screens/Production";
import { Setup } from "./screens/setup/Setup";
import { Stock } from "./screens/Stock";
import { Wages } from "./screens/Wages";
import { Work } from "./screens/Work";
import { LanguageSwitch, SavedPanel } from "./ui";

const TABS = { work: Work, material: Material, production: Production, stock: Stock, wages: Wages };

async function loadMasters(): Promise<Masters> {
  const [user, products, components, workers, workTypes] = await Promise.all([
    api<Masters["user"]>("GET", "/auth/me"),
    api<Masters["products"]>("GET", "/products?limit=1000"),
    api<Masters["components"]>("GET", "/components?limit=1000"),
    api<Masters["workers"]>("GET", "/workers?limit=1000&status=ACTIVE"),
    api<Masters["workTypes"]>("GET", "/work-types?limit=1000&active_only=true"),
  ]);
  return { user, products, components, workers: labelSameNames(workers), workTypes };
}

/** The header and menu around every screen. */
export function Shell(props: { page: Page; userName: string; children: ReactNode }) {
  const t = useText();
  return (
    <>
      <header className="cover">
        <strong>Factory register</strong>
        <LanguageSwitch />
        <a
          className="account"
          href="#/account"
          aria-label={t.account.title}
          aria-current={props.page === "account" || props.page === "setup" ? "page" : undefined}
        >
          <span className="user">{props.userName}</span>
          <PersonIcon />
        </a>
      </header>
      <nav aria-label={t.menu}>
        {TAB_IDS.map((id) => (
          <a key={id} href={`#/${id}`} aria-current={id === props.page ? "page" : undefined}>
            <TabIcon tab={id} />
            {t.tabs[id]}
          </a>
        ))}
      </nav>
      <main className="page">{props.children}</main>
    </>
  );
}

export function App() {
  const t = useText();
  const [signedIn, setSignedIn] = useState(hasToken);
  const [masters, setMasters] = useState<Masters | null>(null);
  const [error, setError] = useState("");
  const [route, setRoute] = useState(() => parsePage(location.hash));
  // Only the newest request may fill the lists, and none after signing out
  const latest = useRef(0);
  const [saved, setSaved] = useState<string | null>(null);
  const closeSaved = useCallback(() => setSaved(null), []);

  const signOut = useCallback(() => {
    latest.current++;
    clearToken();
    setSignedIn(false);
    setMasters(null);
    setSaved(null);
  }, []);

  const load = useCallback(() => {
    setError("");
    const mine = ++latest.current;
    loadMasters().then(
      (all) => mine === latest.current && setMasters(all),
      (e: Error) => mine === latest.current && setError(e.message),
    );
  }, []);

  const reload = useCallback(async () => {
    const mine = ++latest.current;
    try {
      const all = await loadMasters();
      if (mine === latest.current) setMasters(all);
    } catch {
      // The lists already on the phone still work
    }
  }, []);

  useEffect(() => setSignedOutHandler(signOut), [signOut]);
  useEffect(() => {
    if (signedIn) load();
  }, [signedIn, load]);
  // A phone can stay signed in for weeks, so new workers and rates are fetched on every return
  const ready = masters !== null;
  useEffect(() => {
    if (!ready) return;
    const refresh = () => {
      if (document.visibilityState === "visible") void reload();
    };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [ready, reload]);
  useEffect(() => {
    const follow = () => {
      setRoute(parsePage(location.hash));
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  if (!signedIn) return <Login onSignedIn={() => setSignedIn(true)} />;
  if (!masters)
    return (
      <main className="page">
        {error ? (
          <>
            <p className="notice error">{error}</p>
            <button className="primary" onClick={load}>
              {t.tryAgain}
            </button>
            <button className="link" onClick={signOut}>
              {t.signOut}
            </button>
          </>
        ) : (
          <p className="quiet">{t.opening}</p>
        )}
      </main>
    );

  const page = allowedPage(route.page, masters.user.role);
  const Screen = page === "account" || page === "setup" ? null : TABS[page];
  return (
    <MastersContext.Provider value={masters}>
      <ReloadContext.Provider value={reload}>
        <SavedContext.Provider value={setSaved}>
          <Shell page={page} userName={masters.user.full_name}>
            {Screen && <Screen />}
            {page === "account" && <Account onSignOut={signOut} />}
            {page === "setup" && <Setup key={route.section} section={route.section} />}
          </Shell>
          <SavedPanel message={saved} onClose={closeSaved} />
        </SavedContext.Provider>
      </ReloadContext.Provider>
    </MastersContext.Provider>
  );
}
