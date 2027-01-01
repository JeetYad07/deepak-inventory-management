import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { DrawingGuard, loadCharts, useCharts } from "../charts";
import { formatBalance, formatDate, formatNumber, formatShort, formatWholeRupees, localDate, moveDay, weekday } from "../helpers";
import { useLoad, useOnReturn } from "../hooks";
import { ArrowIcon, WarningIcon } from "../icons";
import { useText } from "../language";
import type { Dashboard, SizeMaterial } from "../types";
import { GuideLink, Loaded, ReportLink } from "../ui";
import type { ProductRow } from "./Charts";

export function Today() {
  const [today, setToday] = useState(localDate);
  // Fetched alongside the figures, not after them
  useEffect(() => void loadCharts().catch(() => {}), []);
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
  // The date, the cards and any error are above the chart
  const openFromChart = (next: string) => {
    open(next);
    window.scrollTo(0, 0);
  };
  return (
    <>
      <DaySwitch day={day} today={today} onMove={(days) => open(moveDay(day, days))} />
      <ReportLink />
      <Loaded from={{ ...figures, data: shown && [shown] }} empty="">
        {([data]) => <Shown data={data} day={day} today={today} onDay={openFromChart} />}
      </Loaded>
    </>
  );
}

type FiguresProps = { data: Dashboard; today: string; onDay: (day: string) => void };

/** Figures of another day than the one asked for are never passed off as its own. */
export function Shown({ day, ...figures }: FiguresProps & { day: string }) {
  const { data } = figures;
  const t = useText();
  return (
    <>
      {data.day !== day && <p className="hint" role="status">{t.today.oldFigures(formatDate(data.day))}</p>}
      <Figures {...figures} />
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
        <ArrowIcon to="left" />
      </button>
      <button type="button" aria-label={t.today.dayAfter} disabled={day >= today} onClick={() => onMove(1)}>
        <ArrowIcon to="right" />
      </button>
      <GuideLink to="today" />
    </div>
  );
}

export function Figures({ data, today, onDay }: FiguresProps) {
  const t = useText();
  const material = useRef<HTMLElement>(null);
  const drawing = useCharts();
  const waiting: { key: string; href: string; label: string }[] = [];
  if (data.setup_unfinished) waiting.push({ key: "setup", href: "#/setup", label: t.today.setupUnfinished });
  if (data.corrections_waiting)
    waiting.push({ key: "corrections", href: "#/stock/corrections", label: t.today.corrections(data.corrections_waiting) });
  const low = data.low_materials.length + data.more_low;
  if (data.sizes_without_materials)
    waiting.push({ key: "recipes", href: "#/setup/products", label: t.setup.sizesNoMaterials(data.sizes_without_materials) });
  if (data.work_types_without_rate)
    waiting.push({ key: "rates", href: "#/setup/rates", label: t.setup.workNoRate(data.work_types_without_rate) });
  const lines = waiting.length + (low > 0 ? 1 : 0);

  return (
    <>
      <section className="entry">
        <div className="heading">
          <h2>{t.today.attention}</h2>
          {lines > 0 && (
            <span className="tag waiting">
              <WarningIcon />
              {lines}
            </span>
          )}
        </div>
        {lines === 0 ? (
          <p className="notice ok">{t.today.allWell}</p>
        ) : (
          <div className="ruled">
            {low > 0 && (
              <button type="button" className="line opener" onClick={() => material.current?.scrollIntoView()}>
                <span className="line-name">{t.today.lowMaterials(low)}</span>
                <ArrowIcon to="down" />
              </button>
            )}
            {waiting.map((w) => (
              <a key={w.key} className="line" href={w.href}>
                <span className="line-name">{w.label}</span>
                <ArrowIcon to="right" />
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
          tone={Number(data.to_check) > 0 ? "waiting" : undefined}
        >
          {formatNumber(data.to_check)}
        </Card>
        <Card href={data.day === today ? "#/work" : undefined} label={t.today.workAmount} note={t.today.workers(data.workers_worked)}>
          {formatWholeRupees(data.work_amount)}
        </Card>
        <Card href="#/wages" label={t.today.owed} note={t.today.owedNote} tone={Number(data.owed) > 0 ? "owed" : undefined}>
          {formatWholeRupees(data.owed)}
        </Card>
      </div>
      <div className="pair">
        <Week days={data.week} day={data.day} onDay={onDay} drawing={drawing} />
        {data.products.length > 0 && <Products data={data} drawing={drawing} />}
      </div>
      <div className="pair">
        <Workers data={data} />
        {data.materials.length > 0 && <Materials rows={data.materials} section={material} />}
      </div>
    </>
  );
}

function Card(props: { href?: string; label: string; note: string; tone?: "waiting" | "owed"; children: ReactNode }) {
  // The Work screen always starts on today, so an earlier day does not lead there
  const Tag = props.href ? "a" : "div";
  return (
    <Tag className={props.tone ? `card ${props.tone}` : "card"} href={props.href}>
      <span>{props.label}</span>
      <strong>{props.children}</strong>
      <small>{props.note}</small>
    </Tag>
  );
}

type Drawing = ReturnType<typeof useCharts>;

function Week({ days, day, onDay, drawing }: { days: Dashboard["week"]; day: string; onDay: (day: string) => void; drawing: Drawing }) {
  const t = useText();
  const { charts, failed, retry, broken } = drawing;
  return (
    <section className="entry">
      <h2>{t.today.week}</h2>
      {days.every((d) => Number(d.made) === 0) ? (
        <p className="quiet">{t.today.weekEmpty}</p>
      ) : (
        <>
          <div className="week">
            {charts && (
              <div className="bars" aria-hidden="true">
                <DrawingGuard onError={broken}>
                  <charts.WeekBars days={days} />
                </DrawingGuard>
              </div>
            )}
            {/* A day without production has no bar to carry its number */}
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
                  <span className="plot">{(!charts || Number(d.made) === 0) && <b>{formatShort(d.made)}</b>}</span>
                  <small>
                    {weekday(d.day)}
                    <br />
                    {Number(d.day.slice(8))}
                  </small>
                </button>
              );
            })}
          </div>
          {failed ? (
            <p className="quiet" role="status">
              {t.today.noCharts}{" "}
              <button type="button" className="link" onClick={() => void retry()}>
                {t.tryAgain}
              </button>
            </p>
          ) : (
            <p className="legend">
              <span>{t.production.made}</span>
              <span className="failed">{t.production.rejected}</span>
            </p>
          )}
          <p className="quiet">{t.today.weekHint}</p>
        </>
      )}
    </section>
  );
}

const LONG_NAME = 24;

function Products({ data, drawing }: { data: Dashboard; drawing: Drawing }) {
  const t = useText();
  const { charts, broken } = drawing;
  const rows: ProductRow[] = data.products.map((p) => ({ id: p.product_id, name: p.product_name, made: p.made }));
  if (Number(data.other_products_made) > 0)
    rows.push({ id: "others", name: t.today.otherProducts, made: data.other_products_made, others: true });
  return (
    <section className="entry">
      <h2>{t.today.products}</h2>
      {/* Every line has the same height, so the bars drawn behind meet their names */}
      <div className={rows.some((r) => r.name.length > LONG_NAME) ? "products tall" : "products"}>
        {charts && (
          <div className="bars" aria-hidden="true">
            <DrawingGuard onError={broken}>
              <charts.ProductBars rows={rows} />
            </DrawingGuard>
          </div>
        )}
        <ul>
          {rows.map((r) => (
            <li key={r.id} className="product">
              <span title={r.name}>{r.name}</span>
              <b>{formatNumber(r.made)}</b>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function Workers({ data }: { data: Dashboard }) {
  const t = useText();
  return (
    <section className="entry">
      <h2>{t.today.dayWorkers(formatDate(data.day))}</h2>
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
                  {formatBalance(Math.abs(Number(w.balance)))}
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
          <ArrowIcon to="right" />
        </a>
      )}
    </section>
  );
}

const FIRST_SHOWN = 5;

function Materials({ rows, section }: { rows: SizeMaterial[]; section: RefObject<HTMLElement | null> }) {
  const [all, setAll] = useState(false);
  const t = useText();
  const hidden = all ? 0 : Math.max(0, rows.length - FIRST_SHOWN);
  return (
    <section className="entry" ref={section}>
      <h2>{t.today.material}</h2>
      <p className="quiet">{t.today.materialHint}</p>
      <table>
        <thead>
          <tr>
            <th scope="col">{t.today.size}</th>
            <th scope="col">{t.today.canMake}</th>
            <th scope="col">{t.today.daysLeft}</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, rows.length - hidden).map((m) => (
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
      {hidden > 0 && (
        <button type="button" className="link" onClick={() => setAll(true)}>
          {t.today.moreSizes(hidden)}
        </button>
      )}
    </section>
  );
}
