import { useState } from "react";
import { api } from "../api";
import { filledRows, formatNumber, formatRupees, localDate } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import type { WorkEntry } from "../types";
import { Choice, DateField, Line, Loaded, Notice, Picker, QuantityLine, SaveForm, SizePicker } from "../ui";

export function Work() {
  const { workers, workTypes, sizeKeys } = useMasters();
  const [mode, setMode] = useState<"worker" | "operation">("worker");
  const [date, setDate] = useState(localDate);
  const [sizeId, setSizeId] = useState("");
  const [chosen, setChosen] = useState("");
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const saving = useSave();
  const entries = useLoad<WorkEntry[]>(date ? `/daily-work?work_date=${date}&limit=1000` : null);

  const byWorker = mode === "worker";
  const changeMode = (next: typeof mode) => {
    setMode(next);
    setChosen("");
    setQuantities({});
  };

  const onSave = async () => {
    const head = { ...sizeKeys(sizeId), work_date: date };
    const rows = filledRows(quantities);
    const saved = byWorker
      ? await api<WorkEntry[]>("POST", "/daily-work/worker-wise", {
          ...head,
          worker_id: chosen,
          entries: rows.map(([work_type_id, quantity]) => ({ work_type_id, quantity })),
        })
      : await api<WorkEntry[]>("POST", "/daily-work/operation-wise", {
          ...head,
          work_type_id: chosen,
          entries: rows.map(([worker_id, quantity]) => ({ worker_id, quantity })),
        });
    setQuantities({});
    if (byWorker) setChosen("");
    entries.reload();
    const total = saved.reduce((sum, e) => sum + Number(e.amount), 0);
    return `Work saved. ${formatRupees(total)} added to wages.`;
  };

  return (
    <>
      <h1>Daily work</h1>
      <Choice options={[["worker", "One worker"], ["operation", "One operation"]]} value={mode} onChange={changeMode} />
      <SaveForm saving={saving} button="Save work" onSave={onSave}>
        <DateField label="Date" value={date} onChange={setDate} />
        <SizePicker value={sizeId} onChange={setSizeId} />
        <Picker
          label={byWorker ? "Worker" : "Operation"}
          value={chosen}
          onChange={setChosen}
          options={byWorker ? workers : workTypes}
        />
        <div className="ruled">
          {(byWorker ? workTypes : workers).map((row) => (
            <QuantityLine
              key={row.id}
              label={row.name}
              unit="pcs"
              value={quantities[row.id] ?? ""}
              onChange={(v) => setQuantities({ ...quantities, [row.id]: v })}
            />
          ))}
        </div>
      </SaveForm>

      <h2>Saved for this date</h2>
      <Loaded from={entries} empty="No work saved for this date yet.">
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
  const note = `${entry.work_type_name}, ${entry.product_name} size ${entry.size_name}`;

  if (quantity === null)
    return (
      <Line label={entry.worker_name} note={note}>
        <span className="figure">
          {formatNumber(entry.quantity)}
          <small>{formatRupees(entry.amount)}</small>
        </span>
        <button type="button" className="link" onClick={() => setQuantity(String(Number(entry.quantity)))}>
          Change
        </button>
      </Line>
    );

  const change = () =>
    save(async () => {
      const [[, value]] = filledRows({ quantity });
      await api("PUT", `/daily-work/${entry.id}`, { quantity: value });
      setQuantity(null);
      onChanged();
      return "Changed.";
    });
  return (
    <div>
      <QuantityLine label={entry.worker_name} note={note} unit="pcs" value={quantity} onChange={setQuantity} />
      <Notice notice={notice} />
      <div className="buttons">
        <button type="button" onClick={() => setQuantity(null)}>
          Keep as it was
        </button>
        <button type="button" className="strong" disabled={busy} onClick={change}>
          Save change
        </button>
      </div>
    </div>
  );
}
