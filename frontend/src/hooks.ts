import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { useText } from "./language";
import type { Component, Product, User, Worker, WorkType } from "./types";

export type Masters = {
  user: User;
  products: Product[];
  /** Switched-off ones too, so old records can still name them. */
  components: Component[];
  workers: Worker[];
  workTypes: WorkType[];
};

export const MastersContext = createContext<Masters | null>(null);

/** Fetches the shared lists again, leaving the open screen as it is. */
export const ReloadContext = createContext<() => Promise<void>>(async () => {});
export const useReloadMasters = () => useContext(ReloadContext);

export function useMasters() {
  const masters = useContext(MastersContext);
  const t = useText();
  if (!masters) throw new Error("Masters are not loaded");

  const sizeLabel = (sizeId: string) => {
    for (const product of masters.products) {
      const size = product.sizes.find((s) => s.id === sizeId);
      if (size) return t.sizeOf(product.name, size.size_name);
    }
    return t.unknownSize;
  };
  const componentName = (id: string) => masters.components.find((c) => c.id === id)?.name ?? t.unknownComponent;
  const sizeKeys = (sizeId: string) => {
    const product = masters.products.find((p) => p.sizes.some((s) => s.id === sizeId));
    if (!product) throw new Error(t.chooseSize);
    return { product_id: product.id, product_size_id: sizeId };
  };
  return {
    ...masters,
    components: masters.components.filter((c) => c.is_active),
    allComponents: masters.components,
    sizeLabel,
    componentName,
    sizeKeys,
  };
}

/** Runs whenever someone comes back to the app, which can stay open for weeks. */
export function useOnReturn(action: () => void) {
  const latest = useRef(action);
  useEffect(() => {
    latest.current = action;
  });
  useEffect(() => {
    const act = () => {
      if (document.visibilityState === "visible") latest.current();
    };
    document.addEventListener("visibilitychange", act);
    return () => document.removeEventListener("visibilitychange", act);
  }, []);
}

type LoadState<T> = { path: string | null; data?: T; error?: string };

/** A failed refresh keeps what the same path loaded before, so an open form is not thrown away. */
export function afterLoad<T>(before: LoadState<T>, path: string, result: { data: T } | { error: string }): LoadState<T> {
  if ("data" in result || before.path !== path || before.data === undefined) return { path, ...result };
  return { path, data: before.data, error: result.error };
}

/** Loads a path whenever it, or the optional trigger, changes. A null path loads nothing. */
export function useLoad<T>(path: string | null, trigger?: unknown) {
  const [state, setState] = useState<LoadState<T>>({ path: null });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!path) return;
    let current = true;
    api<T>("GET", path).then(
      (data) => current && setState((before) => afterLoad(before, path, { data })),
      (error: Error) => current && setState((before) => afterLoad(before, path, { error: error.message })),
    );
    return () => {
      current = false;
    };
  }, [path, version, trigger]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  // Never show the previous path's data under the new one
  const fresh = state.path === path ? state : { data: undefined, error: undefined };
  return { data: fresh.data, error: fresh.error, reload };
}

/** Shows a success above every screen, so it outlives the form that saved. */
export const SavedContext = createContext<(message: string | null) => void>(() => {});

/** Runs one save at a time. Errors stay beside the form; a null result has nothing to announce. */
export function useSave() {
  const showSaved = useContext(SavedContext);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  const save = async (action: () => Promise<string | null>) => {
    if (busy) return;
    setBusy(true);
    setNotice(null);
    showSaved(null);
    try {
      showSaved(await action());
    } catch (error) {
      setNotice({ kind: "error", text: (error as Error).message });
    } finally {
      setBusy(false);
    }
  };
  return { busy, notice, save };
}
