import { useState, type ReactNode } from "react";
import { download } from "../api";
import { formatBalance, formatNumber, localDate } from "../helpers";
import { useLoad, useOnReturn, useSave } from "../hooks";
import { useText } from "../language";
import type { MaterialLine, WorkerReport } from "../types";
import { DateField, Line, Loaded, PageTitle, SaveForm } from "../ui";

export function Report() {
  const t = useText();
  const [today, setToday] = useState(localDate);
  // Empty means today, so the page moves on by itself after midnight
  const [chosen, setChosen] = useState<string | null>(null);
  const day = chosen ?? today;
  const report = useLoad<WorkerReport[]>(day ? `/reports/daily-workers?day=${day}` : null);
  useOnReturn(() => {
    setToday(localDate());
    report.reload();
  });
  return (
    <>
      <div>
        <PageTitle guide="work">{t.report.title}</PageTitle>
        <p className="hint">{t.report.about}</p>
      </div>
      <div className="panel">
        <DateField label={t.date} value={day} max={today} onChange={(d) => setChosen(d === today ? null : d)} />
      </div>
      {day && (
        <Loaded from={report} empty={t.report.nothing}>
          {(workers) => (
            <div className="tiles">
              {workers.map((w) => (
                <WorkerCard key={w.worker_id} worker={w} />
              ))}
            </div>
          )}
        </Loaded>
      )}
      <h2>{t.report.excel}</h2>
      {/* A new day on the page is also the new start for the file */}
      <ExcelForm key={day} day={day} today={today} />
    </>
  );
}

function ExcelForm({ day, today }: { day: string; today: string }) {
  const t = useText();
  const [from, setFrom] = useState(day);
  const [to, setTo] = useState(day);
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.report.download}
      onSave={async () => {
        await download(`/reports/daily-workers.xlsx?start=${from}&end=${to}`, `factory-report-${from}-to-${to}.xlsx`);
        return null;
      }}
    >
      <DateField label={t.report.from} value={from} max={today} onChange={setFrom} />
      <DateField label={t.report.to} value={to} max={today} onChange={setTo} />
    </SaveForm>
  );
}

const MOVEMENTS = [["CONSUMPTION", "used"], ["RETURN", "returned"], ["SCRAP", "scrap"]] as const;

/** Types of work are listed apart and never added up: the same piece passes through several. */
export function WorkerCard({ worker }: { worker: WorkerReport }) {
  const t = useText();
  return (
    <section className="entry">
      <div className="heading">
        <h2>
          {worker.worker_name}
          <small>{worker.worker_code}</small>
        </h2>
        {Number(worker.work_amount) > 0 && <span className="figure">{formatBalance(Number(worker.work_amount))}</span>}
      </div>
      <Materials title={t.report.given} rows={worker.given} />
      <Part title={t.report.work} show={worker.work.length > 0}>
        {worker.work.map((w, i) => (
          <Line key={i} label={w.work_type_name} note={t.sizeOf(w.product_name, w.size_name)}>
            <span className="figure">
              {formatNumber(w.quantity)} <span className="unit">{w.unit.toLowerCase()}</span>
              {w.amount !== null && <small>{formatBalance(Number(w.amount))}</small>}
            </span>
          </Line>
        ))}
      </Part>
      {MOVEMENTS.map(([type, name]) => (
        <Materials key={type} title={t.material[name]} rows={worker.moved.filter((m) => m.movement_type === type)} />
      ))}
      <Materials title={t.report.heldNow} rows={worker.held_now} />
    </section>
  );
}

function Materials({ title, rows }: { title: string; rows: MaterialLine[] }) {
  const t = useText();
  return (
    <Part title={title} show={rows.length > 0}>
      {rows.map((m, i) => (
        <Line key={i} label={m.component_name} note={t.sizeOf(m.product_name, m.size_name)}>
          <span className="figure">
            {formatNumber(m.quantity)} <span className="unit">{m.unit.toLowerCase()}</span>
          </span>
        </Line>
      ))}
    </Part>
  );
}

function Part({ title, show, children }: { title: string; show: boolean; children: ReactNode }) {
  if (!show) return null;
  return (
    <>
      <h3 className="part">{title}</h3>
      <div className="ruled">{children}</div>
    </>
  );
}
