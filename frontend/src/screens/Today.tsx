import { useEffect, useRef, useState } from "react";
import { formatDate, formatNumber, formatRupees, localDate, moveDay } from "../helpers";
import { useLoad, useOnReturn } from "../hooks";
import { useText } from "../language";
import type { Dashboard } from "../types";
import { Line, Loaded } from "../ui";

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
  const move = (days: number) => {
    const next = moveDay(day, days);
    setChosen(next >= today ? null : next);
  };
  return (
    <>
      <DaySwitch day={day} today={today} onMove={move} />
      <Loaded from={{ ...figures, data: shown && [shown] }} empty="">
        {([data]) => <Shown data={data} day={day} />}
      </Loaded>
    </>
  );
}

/** Figures of another day than the one asked for are never passed off as its own. */
export function Shown({ data, day }: { data: Dashboard; day: string }) {
  const t = useText();
  return (
    <>
      {data.day !== day && <p className="hint">{t.today.oldFigures(formatDate(data.day))}</p>}
      <Figures data={data} />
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

export function Figures({ data }: { data: Dashboard }) {
  const t = useText();
  const waiting: { key: string; href: string; label: string; note?: string }[] = [];
  if (data.setup_unfinished) waiting.push({ key: "setup", href: "#/setup", label: t.today.setupUnfinished });
  if (data.corrections_waiting)
    waiting.push({ key: "corrections", href: "#/stock/corrections", label: t.today.corrections(data.corrections_waiting) });
  for (const m of data.low_materials)
    waiting.push({
      key: m.product_size_id,
      href: "#/stock",
      label: t.sizeOf(m.product_name, m.size_name),
      note: t.today.low(m.component_name, formatNumber(m.pieces_left), formatNumber(m.days_left)),
    });
  if (data.more_low) waiting.push({ key: "more", href: "#/stock", label: t.today.moreLow(data.more_low) });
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
                <span className="line-name">
                  {w.label}
                  {w.note && <small className="short">{w.note}</small>}
                </span>
                <span aria-hidden="true">›</span>
              </a>
            ))}
          </div>
        )}
      </section>
      <section className="entry">
        <h2>{t.production.title}</h2>
        <dl className="counts">
          <div>
            <dt>{t.production.made}</dt>
            <dd>{formatNumber(data.made)}</dd>
          </div>
          <div>
            <dt>{t.production.accepted}</dt>
            <dd>{formatNumber(data.accepted)}</dd>
          </div>
          <div>
            <dt>{t.production.rejected}</dt>
            <dd>{formatNumber(data.rejected)}</dd>
          </div>
          <div className={Number(data.to_check) > 0 ? "waiting" : undefined}>
            <dt>{t.production.toCheck}</dt>
            <dd>{formatNumber(data.to_check)}</dd>
          </div>
        </dl>
        <p className="quiet">{t.today.madeBefore(formatNumber(data.made_day_before))}</p>
      </section>
      <section className="entry">
        <h2>{t.wages.title}</h2>
        <div className="ruled">
          <Line label={t.today.workAmount} note={t.today.workers(data.workers_worked)}>
            <span className="figure">{formatRupees(data.work_amount)}</span>
          </Line>
          <a className="line" href="#/wages">
            <span className="line-name">
              {t.today.owed}
              <small>{t.today.owedNote}</small>
            </span>
            <span className="figure">{formatRupees(data.owed)}</span>
            <span aria-hidden="true">›</span>
          </a>
        </div>
      </section>
    </>
  );
}
