import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, clearToken, hasToken, setSignedOutHandler } from "./api";
import { MastersContext, SavedContext, type Masters } from "./hooks";
import { TabIcon, type Tab } from "./icons";
import { useText } from "./language";
import { Login } from "./screens/Login";
import { Material } from "./screens/Material";
import { Production } from "./screens/Production";
import { Stock } from "./screens/Stock";
import { Wages } from "./screens/Wages";
import { Work } from "./screens/Work";
import { LanguageSwitch, SavedPanel } from "./ui";

const TABS = { work: Work, material: Material, production: Production, stock: Stock, wages: Wages };

const tabFromAddress = (): Tab => {
  const name = location.hash.replace("#/", "");
  return name in TABS ? (name as Tab) : "work";
};

async function loadMasters(): Promise<Masters> {
  const [user, products, components, workers, workTypes] = await Promise.all([
    api<Masters["user"]>("GET", "/auth/me"),
    api<Masters["products"]>("GET", "/products?limit=1000"),
    api<Masters["components"]>("GET", "/components?limit=1000&active_only=true"),
    api<Masters["workers"]>("GET", "/workers?limit=1000&status=ACTIVE"),
    api<Masters["workTypes"]>("GET", "/work-types?limit=1000&active_only=true"),
  ]);
  return { user, products, components, workers, workTypes };
}

/** The header and menu around every screen. */
export function Shell(props: { tab: Tab; userName: string; onSignOut: () => void; children: ReactNode }) {
  const t = useText();
  return (
    <>
      <header className="cover">
        <strong>Factory register</strong>
        <span className="user">{props.userName}</span>
        <LanguageSwitch />
        <button type="button" onClick={props.onSignOut}>
          {t.signOut}
        </button>
      </header>
      <nav aria-label={t.menu}>
        {(Object.keys(TABS) as Tab[]).map((id) => (
          <a key={id} href={`#/${id}`} aria-current={id === props.tab ? "page" : undefined}>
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
  const [tab, setTab] = useState(tabFromAddress);
  const [saved, setSaved] = useState<string | null>(null);
  const closeSaved = useCallback(() => setSaved(null), []);

  const signOut = useCallback(() => {
    clearToken();
    setSignedIn(false);
    setMasters(null);
    setSaved(null);
  }, []);

  const load = useCallback(() => {
    setError("");
    loadMasters().then(setMasters, (e: Error) => setError(e.message));
  }, []);

  useEffect(() => setSignedOutHandler(signOut), [signOut]);
  useEffect(() => {
    if (signedIn) load();
  }, [signedIn, load]);
  useEffect(() => {
    const follow = () => {
      setTab(tabFromAddress());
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

  const Screen = TABS[tab];
  return (
    <MastersContext.Provider value={masters}>
      <SavedContext.Provider value={setSaved}>
        <Shell tab={tab} userName={masters.user.full_name} onSignOut={signOut}>
          <Screen />
        </Shell>
        <SavedPanel message={saved} onClose={closeSaved} />
      </SavedContext.Provider>
    </MastersContext.Provider>
  );
}
