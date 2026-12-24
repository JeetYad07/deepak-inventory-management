import { useState } from "react";
import { api } from "../api";
import { filledRows, formatNumber, formatRupees, localDate } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import { useText } from "../language";
import { addRecent, LONG_LIST, matching, readRecent, recentFirst } from "../lists";
import type { WorkEntry } from "../types";
import { Choice, DateField, Line, Loaded, Notice, Picker, QuantityLine, SaveForm, SizePicker } from "../ui";

export function Work() {
  const { workers, workTypes, sizeKeys } = useMasters();
  const t = useText();
  const [mode, setMode] = useState<"worker" | "operation">("worker");
  const [date, setDate] = useState(localDate);
  const [sizeId, setSizeId] = useState("");
  const [chosen, setChosen] = useState("");
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [search, setSearch] = useState("");
  const [recent, setRecent] = useState(() => ({ workers: readRecent("workers"), operations: readRecent("operations") }));
  const saving = useSave();
  const entries = useLoad<WorkEntry[]>(date ? `/daily-work?work_date=${date}&limit=1000` : null);

  const byWorker = mode === "worker";
  const workerRows = recentFirst(workers, recent.workers);
  const operationRows = recentFirst(workTypes, recent.operations);
  const rows: { id: string; name: string }[] = byWorker ? operationRows : workerRows;
  const shown = matching(rows, search, quantities);
  const changeMode = (next: typeof mode) => {
    setMode(next);
    setSearch("");
    setChosen("");
    setQuantities({});
  };

  const onSave = async () => {
    const head = { ...sizeKeys(sizeId), work_date: date };
    const filled = filledRows(quantities);
    const saved = byWorker
      ? await api<WorkEntry[]>("POST", "/daily-work/worker-wise", {
          ...head,
          worker_id: chosen,
          entries: filled.map(([work_type_id, quantity]) => ({ work_type_id, quantity })),
        })
      : await api<WorkEntry[]>("POST", "/daily-work/operation-wise", {
          ...head,
          work_type_id: chosen,
          entries: filled.map(([worker_id, quantity]) => ({ worker_id, quantity })),
        });
    const used = filled.map(([id]) => id);
    setRecent({
      workers: addRecent("workers", byWorker ? [chosen] : used),
      operations: addRecent("operations", byWorker ? used : [chosen]),
    });
    setSearch("");
    setQuantities({});
    if (byWorker) setChosen("");
    entries.reload();
    const total = saved.reduce((sum, e) => sum + Number(e.amount), 0);
    return t.work.saved(formatRupees(total));
  };

  return (
    <>
      <h1>{t.work.title}</h1>
      <Choice options={[["worker", t.work.oneWorker], ["operation", t.work.oneOperation]]} value={mode} onChange={changeMode} />
      <SaveForm saving={saving} button={t.work.save} onSave={onSave}>
        <DateField label={t.date} value={date} onChange={setDate} />
        <SizePicker value={sizeId} onChange={setSizeId} />
        <Picker
          label={byWorker ? t.worker : t.operation}
          value={chosen}
          onChange={setChosen}
          options={byWorker ? workerRows : operationRows}
        />
        {rows.length > LONG_LIST && (
          <input
            type="search"
            className="search"
            aria-label={t.work.search}
            placeholder={t.work.search}
            autoComplete="off"
            enterKeyHint="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              // Enter closes the keyboard; it must not save the form
              if (e.key !== "Enter") return;
              e.preventDefault();
              e.currentTarget.blur();
            }}
          />
        )}
        {search && shown.length === 0 && <p className="quiet">{t.work.noMatch}</p>}
        <div className="ruled">
          {shown.map((row) => (
            <QuantityLine
              key={row.id}
              label={row.name}
              unit={t.pieces}
              value={quantities[row.id] ?? ""}
              onChange={(v) => setQuantities({ ...quantities, [row.id]: v })}
            />
          ))}
        </div>
      </SaveForm>

      <h2>{t.work.savedForDate}</h2>
      <Loaded from={entries} empty={t.work.noneForDate}>
        {(rows) => (
          <div className="ruled">
            {rows.map((e) => (
              <Entry key={e.id} entry={e} onChanged={entries.reload} />
            ))}
          </div>
        )}
      </Loaded>
    </>
  );
}

function Entry({ entry, onChanged }: { entry: WorkEntry; onChanged: () => void }) {
  const [quantity, setQuantity] = useState<string | null>(null);
  const { busy, notice, save } = useSave();
  const t = useText();
  const note = `${entry.work_type_name}, ${t.sizeOf(entry.product_name, entry.size_name)}`;

  if (quantity === null)
    return (
      <Line label={entry.worker_name} note={note}>
        <span className="figure">
          {formatNumber(entry.quantity)}
          <small>{formatRupees(entry.amount)}</small>
        </span>
        <button type="button" className="link" onClick={() => setQuantity(String(Number(entry.quantity)))}>
          {t.work.change}
        </button>
      </Line>
    );

  const change = () =>
    save(async () => {
      const [[, value]] = filledRows({ quantity });
      await api("PUT", `/daily-work/${entry.id}`, { quantity: value });
      setQuantity(null);
      onChanged();
      return t.work.changed;
    });
  return (
    <div>
      <QuantityLine label={entry.worker_name} note={note} unit={t.pieces} value={quantity} onChange={setQuantity} />
      <Notice notice={notice} />
      <div className="buttons">
        <button type="button" onClick={() => setQuantity(null)}>
          {t.work.keep}
        </button>
        <button type="button" className="strong" disabled={busy} onClick={change}>
          {t.work.saveChange}
        </button>
      </div>
    </div>
  );
}
