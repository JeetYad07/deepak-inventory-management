type Kind = "workers" | "operations";
const key = (kind: Kind) => `factory-register-recent-${kind}`;

/** Lists longer than this get a search box. */
export const LONG_LIST = 8;

export function recentFirst<T extends { id: string }>(rows: T[], recent: string[]): T[] {
  const place = (row: T) => {
    const at = recent.indexOf(row.id);
    return at === -1 ? recent.length : at;
  };
  return [...rows].sort((a, b) => place(a) - place(b));
}

/** Rows whose name matches, plus every row typed in since the last save, even if now empty. */
export function matching<T extends { id: string; name: string }>(
  rows: T[],
  search: string,
  typed: Record<string, string>,
): T[] {
  const wanted = search.trim().toLowerCase();
  return rows.filter((row) => row.name.toLowerCase().includes(wanted) || row.id in typed);
}

/** Two workers may share a name. Their codes then tell them apart. */
export function labelSameNames<T extends { name: string; worker_code: string }>(workers: T[]): T[] {
  const key = (w: T) => w.name.trim().toLowerCase();
  const seen = new Map<string, number>();
  for (const w of workers) seen.set(key(w), (seen.get(key(w)) ?? 0) + 1);
  return workers.map((w) => (seen.get(key(w))! > 1 ? { ...w, name: `${w.name} (${w.worker_code})` } : w));
}

/** Adds back typed rows whose worker or operation is no longer offered, so nothing is sent unseen. */
export function keepTyped<T extends { id: string; name: string }>(
  rows: T[],
  names: Map<string, string>,
  typed: Record<string, string>,
  label: (name: string) => string,
): (T | { id: string; name: string })[] {
  const gone = Object.keys(typed).filter((id) => names.has(id) && !rows.some((r) => r.id === id));
  return [...rows, ...gone.map((id) => ({ id, name: label(names.get(id)!) }))];
}

/** What is offered, plus any switched-off one that already has a line, so saving cannot hide or drop it. */
export const inUseOrTyped = <T extends { id: string; is_active: boolean }>(rows: T[], typed: Record<string, string>) =>
  rows.filter((row) => row.is_active || row.id in typed);

type Named = { id: string; name: string };

/** Adds people who left the factory but still hold material, so it can be taken back. */
export function withLeavers(
  workers: Named[],
  held: { worker_id: string; worker_name: string; outstanding_quantity: string }[],
  label: (name: string) => string,
): Named[] {
  const known = new Set(workers.map((w) => w.id));
  const leavers = new Map(
    held
      .filter((h) => !known.has(h.worker_id) && Number(h.outstanding_quantity) > 0)
      .map((h) => [h.worker_id, { id: h.worker_id, name: label(h.worker_name) }]),
  );
  return [...workers, ...leavers.values()];
}

export function readRecent(kind: Kind): string[] {
  try {
    const kept: unknown = JSON.parse(localStorage.getItem(key(kind)) ?? "[]");
    return Array.isArray(kept) ? kept.filter((id) => typeof id === "string") : [];
  } catch {
    return [];
  }
}

export function addRecent(kind: Kind, ids: string[]): string[] {
  const recent = [...new Set([...ids, ...readRecent(kind)])].slice(0, 8);
  try {
    localStorage.setItem(key(kind), JSON.stringify(recent));
  } catch {
    // Without storage the order simply stays as it was
  }
  return recent;
}
