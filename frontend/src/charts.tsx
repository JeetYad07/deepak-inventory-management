import { Component, useCallback, useEffect, useState, type ReactNode } from "react";
import { useOnReturn } from "./hooks";

type Charts = typeof import("./screens/Charts");

let arrived: Charts | undefined;

export async function loadCharts(): Promise<Charts> {
  arrived ??= await import("./screens/Charts");
  return arrived;
}

/** The charts are a separate download. Until they arrive, or if they fail, the page shows the numbers alone. */
export function useCharts() {
  const [charts, setCharts] = useState(arrived);
  const [failed, setFailed] = useState(false);
  const load = useCallback(() => {
    setFailed(false);
    return loadCharts().then(setCharts, () => setFailed(true));
  }, []);
  useEffect(() => void load(), [load]);
  useOnReturn(() => {
    if (failed) void load();
  });
  const retry = async () => {
    try {
      setCharts(await loadCharts());
      setFailed(false);
    } catch {
      // After an update an open page asks for a file that is gone. If the server answers, a fresh page has the new one.
      const answer = await fetch("/", { cache: "no-store" }).catch(() => null);
      if (answer?.ok) location.reload();
    }
  };
  return { charts: failed ? undefined : charts, failed, retry, broken: () => setFailed(true) };
}

/** A fault in the drawing must not take the owner's figures with it. */
export class DrawingGuard extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch() {
    this.props.onError();
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}
