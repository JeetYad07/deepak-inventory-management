/** The bars of the owner's page. The only file that uses Recharts, so only the owner's phone downloads it. */
import { Bar, BarChart, BarStack, LabelList, ResponsiveContainer, XAxis, YAxis } from "recharts";
import { formatShort } from "../helpers";
import type { Dashboard } from "../types";

// On a shorter bar the thinnest visible red would look like most of the day
const SHORTEST_WITH_FAILED = 0.1;
const ROUND = 4;

export function weekBars(days: Dashboard["week"]) {
  const most = Math.max(...days.map((d) => Number(d.made)));
  return days.map((d) => {
    const made = Number(d.made);
    const failed = made >= most * SHORTEST_WITH_FAILED ? Number(d.rejected) : 0;
    return { day: d.day, good: made - failed, failed, label: formatShort(made) };
  });
}

const visible = (value: unknown) => (Number(value) > 0 ? 3 : 0);

/** Drawn behind the day buttons, which carry the words and the taps. */
export function WeekBars({ days }: { days: Dashboard["week"] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={weekBars(days)} margin={{ top: 24, right: 0, bottom: 0, left: 0 }} accessibilityLayer={false}>
        <XAxis dataKey="day" hide />
        <YAxis hide domain={[0, "dataMax"]} />
        <BarStack radius={[ROUND, ROUND, 0, 0]}>
          <Bar dataKey="good" fill="var(--bar)" barSize={22} minPointSize={visible} isAnimationActive={false} />
          <Bar dataKey="failed" fill="var(--cloth)" barSize={22} minPointSize={visible} isAnimationActive={false}>
            <LabelList dataKey="label" position="top" fill="var(--ink)" />
          </Bar>
        </BarStack>
      </BarChart>
    </ResponsiveContainer>
  );
}

export type ProductRow = { id: string; name: string; made: string; others?: boolean };

/** Drawn behind the list of names and numbers, one bar for each line. */
export function ProductBars({ rows }: { rows: ProductRow[] }) {
  const bars = rows.map((r) => ({ id: r.id, made: Number(r.made), fill: r.others ? "var(--ink-soft)" : "var(--bar)" }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={bars}
        layout="vertical"
        margin={{ top: 0, right: 0, bottom: 0, left: 0 }}
        accessibilityLayer={false}
      >
        <XAxis type="number" hide domain={[0, "dataMax"]} />
        <YAxis type="category" dataKey="id" hide />
        <Bar dataKey="made" background={{ fill: "#e2e8f0", radius: ROUND }} barSize={12} minPointSize={visible} radius={[0, ROUND, ROUND, 0]} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}
