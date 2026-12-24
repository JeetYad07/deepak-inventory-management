import { useCallback, useEffect, useState } from "react";
import { api, clearToken, hasToken, setSignedOutHandler } from "./api";
import { MastersContext, type Masters } from "./hooks";
import { Login } from "./screens/Login";
import { Material } from "./screens/Material";
import { Production } from "./screens/Production";
import { Stock } from "./screens/Stock";
import { Wages } from "./screens/Wages";
import { Work } from "./screens/Work";

const TABS = { work: Work, material: Material, production: Production, stock: Stock, wages: Wages };
const NAMES = { work: "Work", material: "Material", production: "Production", stock: "Stock", wages: "Wages" };
type Tab = keyof typeof TABS;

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

export function App() {
  const [signedIn, setSignedIn] = useState(hasToken);
  const [masters, setMasters] = useState<Masters | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState(tabFromAddress);

  const signOut = useCallback(() => {
    clearToken();
    setSignedIn(false);
    setMasters(null);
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
              Try again
            </button>
            <button className="link" onClick={signOut}>
              Sign out
            </button>
          </>
        ) : (
          <p className="quiet">Opening the register</p>
        )}
      </main>
    );

  const Screen = TABS[tab];
  return (
    <MastersContext.Provider value={masters}>
      <header className="cover">
        <strong>Factory register</strong>
        <span>{masters.user.full_name}</span>
        <button type="button" onClick={signOut}>
          Sign out
        </button>
      </header>
      <nav aria-label="Main">
        {(Object.keys(TABS) as Tab[]).map((id) => (
          <a key={id} href={`#/${id}`} aria-current={id === tab ? "page" : undefined}>
            {NAMES[id]}
          </a>
        ))}
      </nav>
      <main className="page">
        <Screen />
      </main>
    </MastersContext.Provider>
  );
}
