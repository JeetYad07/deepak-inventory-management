import { useEffect, useRef, useState, type ReactNode } from "react";
import { formatDate, formatNumber, formatShort, formatWholeRupees, localDate, moveDay, weekday } from "../helpers";
import { useLoad, useOnReturn } from "../hooks";
import { useText } from "../language";
import type { Dashboard, SizeMaterial } from "../types";
import { Loaded } from "../ui";

export function Today() {
  const [today, setToday] = useState(localDate);
  // Empty means today, so the page moves on by itself after midnight
  const [chosen, setChosen] = useState<string | null>(null);
  const day = chosen ?? today;
  const figures = useLoad<Dashboard>(`/dashboard?day=${day}&today=${today}`);
  useOnReturn(() => {
    setToday(localDate());
    figures.reload();
  });
  // A new day on a weak signal would otherwise leave the page empty
  const last = useRef<Dashboard>(undefined);
  useEffect(() => {
    if (figures.data) last.current = figures.data;
  }, [figures.data]);
  const shown = figures.data ?? last.current;
  const open = (next: string) => setChosen(next >= today ? null : next);
  return (
    <>
      <DaySwitch day={day} today={today} onMove={(days) => open(moveDay(day, days))} />
      <Loaded from={{ ...figures, data: shown && [shown] }} empty="">
        {([data]) => <Shown data={data} day={day} onDay={open} />}
      </Loaded>
    </>
  );
}

/** Figures of another day than the one asked for are never passed off as its own. */
export function Shown({ data, day, onDay }: { data: Dashboard; day: string; onDay: (day: string) => void }) {
  const t = useText();
  return (
    <>
      {data.day !== day && <p className="hint">{t.today.oldFigures(formatDate(data.day))}</p>}
      <Figures data={data} onDay={onDay} />
    </>
  );
}

export function DaySwitch({ day, today, onMove }: { day: string; today: string; onMove: (days: number) => void }) {
  const t = useText();
  return (
    <div className="day">
      <h1>
        {day === today ? t.today.title : t.today.earlier}
        <small>{formatDate(day)}</small>
      </h1>
      <button type="button" aria-label={t.today.dayBefore} onClick={() => onMove(-1)}>
        ‹
      </button>
      <button type="button" aria-label={t.today.dayAfter} disabled={day >= today} onClick={() => onMove(1)}>
        ›
      </button>
    </div>
  );
}

export function Figures({ data, onDay }: { data: Dashboard; onDay: (day: string) => void }) {
  const t = useText();
  const waiting: { key: string; href: string; label: string }[] = [];
  if (data.setup_unfinished) waiting.push({ key: "setup", href: "#/setup", label: t.today.setupUnfinished });
  if (data.corrections_waiting)
    waiting.push({ key: "corrections", href: "#/stock/corrections", label: t.today.corrections(data.corrections_waiting) });
  const low = data.low_materials.length + data.more_low;
  if (low) waiting.push({ key: "low", href: "#/stock", label: t.today.lowMaterials(low) });
  if (data.sizes_without_materials)
    waiting.push({ key: "recipes", href: "#/setup/products", label: t.setup.sizesNoMaterials(data.sizes_without_materials) });
  if (data.work_types_without_rate)
    waiting.push({ key: "rates", href: "#/setup/rates", label: t.setup.workNoRate(data.work_types_without_rate) });

  return (
    <>
      <section className="entry">
        <h2>{t.today.attention}</h2>
        {waiting.length === 0 ? (
          <p className="notice ok">{t.today.allWell}</p>
        ) : (
          <div className="ruled">
            {waiting.map((w) => (
              <a key={w.key} className="line" href={w.href}>
                <span className="line-name">{w.label}</span>
                <span aria-hidden="true">›</span>
              </a>
            ))}
          </div>
        )}
      </section>
      <div className="cards">
        <Card href="#/production" label={t.production.made} note={t.today.madeBefore(formatNumber(data.made_day_before))}>
          {formatNumber(data.made)}
        </Card>
        <Card
          href="#/production"
          label={t.production.toCheck}
          note={t.today.checked(formatNumber(data.accepted), formatNumber(data.rejected))}
          waiting={Number(data.to_check) > 0}
        >
          {formatNumber(data.to_check)}
        </Card>
        <Card href="#/work" label={t.today.workAmount} note={t.today.workers(data.workers_worked)}>
          {formatWholeRupees(data.work_amount)}
        </Card>
        <Card href="#/wages" label={t.today.owed} note={t.today.owedNote}>
          {formatWholeRupees(data.owed)}
        </Card>
      </div>
      <div className="pair">
        <Week days={data.week} day={data.day} onDay={onDay} />
        {data.products.length > 0 && <Products data={data} />}
      </div>
      <div className="pair">
        <Workers data={data} />
        {data.materials.length > 0 && <Materials rows={data.materials} />}
      </div>
    </>
  );
}

function Card(props: { href: string; label: string; note: string; waiting?: boolean; children: ReactNode }) {
  return (
    <a className={props.waiting ? "card waiting" : "card"} href={props.href}>
      <span>{props.label}</span>
      <strong>{props.children}</strong>
      <small>{props.note}</small>
    </a>
  );
}

const percent = (part: string, whole: number) => `${(Number(part) / whole) * 100}%`;

function Week({ days, day, onDay }: { days: Dashboard["week"]; day: string; onDay: (day: string) => void }) {
  const t = useText();
  const most = Math.max(...days.map((d) => Number(d.made)));
  return (
    <section className="entry">
      <h2>{t.today.week}</h2>
      {most === 0 ? (
        <p className="quiet">{t.today.weekEmpty}</p>
      ) : (
        <>
          <div className="week">
            {days.map((d) => {
              const label = t.today.weekDay(formatDate(d.day), formatNumber(d.made), formatNumber(d.rejected));
              return (
                <button
                  key={d.day}
                  type="button"
                  aria-label={label}
                  title={label}
                  aria-current={d.day === day ? "date" : undefined}
                  onClick={() => onDay(d.day)}
                >
                  <span className="plot">
                    <b>{formatShort(d.made)}</b>
                    {Number(d.made) > 0 && (
                      <span className="bar" style={{ height: percent(d.made, most) }}>
                        {Number(d.rejected) > 0 && (
                          <span className="failed" style={{ height: percent(d.rejected, Number(d.made)) }} />
                        )}
                      </span>
                    )}
                  </span>
                  <small>
                    {weekday(d.day)}
                    <br />
                    {Number(d.day.slice(8))}
                  </small>
                </button>
              );
            })}
          </div>
          <p className="legend">
            <span>{t.production.made}</span>
            <span className="failed">{t.production.rejected}</span>
          </p>
          <p className="quiet">{t.today.weekHint}</p>
        </>
      )}
    </section>
  );
}

function Products({ data }: { data: Dashboard }) {
  const t = useText();
  const others = Number(data.other_products_made);
  const rows = data.products.map((p) => ({ id: p.product_id, name: p.product_name, made: p.made }));
  if (others > 0) rows.push({ id: "others", name: t.today.otherProducts, made: data.other_products_made });
  const most = Math.max(...rows.map((r) => Number(r.made)));
  return (
    <section className="entry">
      <h2>{t.today.products}</h2>
      <ul className="products">
        {rows.map((r) => (
          <li key={r.id} className="product">
            <span>{r.name}</span>
            <b>{formatNumber(r.made)}</b>
            <span className={r.id === "others" ? "bar others" : "bar"} style={{ width: percent(r.made, most) }} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function Workers({ data }: { data: Dashboard }) {
  const t = useText();
  return (
    <section className="entry">
      <h2>{t.today.dayWorkers}</h2>
      {data.workers.length === 0 ? (
        <p className="quiet">{t.work.noneForDate}</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th scope="col">{t.worker}</th>
              <th scope="col">{t.today.earned}</th>
              <th scope="col">{t.today.owedNow}</th>
            </tr>
          </thead>
          <tbody>
            {data.workers.map((w) => (
              <tr key={w.worker_id}>
                <th scope="row">{w.name_is_shared ? `${w.name} (${w.worker_code})` : w.name}</th>
                <td>{formatWholeRupees(w.amount)}</td>
                <td>
                  {formatWholeRupees(Math.abs(Number(w.balance)))}
                  {Number(w.balance) < 0 && <small>{t.wages.advance}</small>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {data.workers_worked > data.workers.length && (
        <a className="line" href="#/wages">
          <span className="line-name">{t.today.allWorkers}</span>
          <span aria-hidden="true">›</span>
        </a>
      )}
    </section>
  );
}

function Materials({ rows }: { rows: SizeMaterial[] }) {
  const t = useText();
  return (
    <section className="entry">
      <h2>{t.today.material}</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">{t.component}</th>
            <th scope="col">{t.today.canMake}</th>
            <th scope="col">{t.today.daysLeft}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.product_size_id} className={m.low ? "low" : undefined}>
              <th scope="row">
                {t.sizeOf(m.product_name, m.size_name)}
                <small>
                  {m.component_name}
                  {m.low && ` ${t.today.isLow}`}
                </small>
              </th>
              <td>{formatNumber(m.pieces_left)}</td>
              <td>{formatNumber(m.days_left)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
