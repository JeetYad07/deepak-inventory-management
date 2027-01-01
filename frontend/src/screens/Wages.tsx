import { useState, type FormEvent } from "react";
import { api, download } from "../api";
import { filledRows, formatDate, formatNumber, formatRupees, localDate } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import { useText } from "../language";
import { labelSameNames } from "../lists";
import { isEmpty, monthName, recentMonths, slipLines, slipText, usualMonth, whatsAppLink, type Slip } from "../slip";
import type { Earnings, EarningsRow, Payment } from "../types";
import { Field, Line, Loaded, Notice, Picker, QuantityLine, SaveForm, TabTitle } from "../ui";

const MODES = ["CASH", "UPI", "BANK_TRANSFER", "CHEQUE"] as const;

export function Wages() {
  const [openId, setOpenId] = useState("");
  const t = useText();
  const report = useLoad<EarningsRow[]>("/reports/worker-earnings");
  return (
    <>
      <TabTitle tab="wages" />
      <Loaded from={report} empty={t.wages.noWorkers}>
        {(rows) =>
          labelSameNames(rows.map((r) => ({ ...r, name: r.worker_name }))).map((w) => {
            return (
              <section key={w.worker_id} className="entry person">
                <button
                  type="button"
                  className="line opener"
                  aria-expanded={openId === w.worker_id}
                  onClick={() => setOpenId(openId === w.worker_id ? "" : w.worker_id)}
                >
                  <span className="line-name">
                    {w.name}
                    <small>
                      {t.wages.earnedPaid(formatRupees(w.total_earned), formatRupees(w.total_paid))}
                    </small>
                  </span>
                  <Balance amount={Number(w.outstanding_balance)} />
                </button>
                {openId === w.worker_id && <WorkerWages workerId={w.worker_id} onPaid={report.reload} />}
              </section>
            );
          })
        }
      </Loaded>
      <h2>{t.wages.salaryExcel}</h2>
      <SalaryForm />
    </>
  );
}

/** Every worker's month in one file, for the owner's own records. */
function SalaryForm() {
  const today = localDate();
  const [month, setMonth] = useState(() => usualMonth(today));
  const saving = useSave();
  const t = useText();
  return (
    <SaveForm
      saving={saving}
      button={t.report.download}
      onSave={async () => {
        await download(`/reports/monthly-salary.xlsx?month=${month}`, `salary-${month}.xlsx`);
        return null;
      }}
    >
      <Picker label={t.slip.month} value={month} onChange={setMonth} options={recentMonths(today, 12).map((id) => ({ id, name: monthName(id) }))} />
    </SaveForm>
  );
}

export function Balance({ amount }: { amount: number }) {
  const t = useText();
  return (
    <span className={amount > 0 ? "figure owed" : "figure"}>
      {formatRupees(Math.abs(amount))}
      <small>{amount < 0 ? t.wages.advance : t.wages.toPay}</small>
    </span>
  );
}

function WorkerWages({ workerId, onPaid }: { workerId: string; onPaid: () => void }) {
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState("CASH");
  const saving = useSave();
  const { user } = useMasters();
  const t = useText();
  const earnings = useLoad<Earnings>(`/workers/${workerId}/earnings`);
  const payments = useLoad<Payment[]>(`/workers/${workerId}/payments`);
  return (
    <>
      <h3>{t.wages.workDone}</h3>
      <Loaded from={{ ...earnings, data: earnings.data?.breakdown_by_operation }} empty={t.wages.noWork}>
        {(rows) => (
          <div className="ruled">
            {rows.map((r) => (
              <Line key={r.work_type_id} label={r.work_type_name} note={`${formatNumber(r.total_quantity)} ${t.pieces}`}>
                <span className="figure">{formatRupees(r.total_amount)}</span>
              </Line>
            ))}
          </div>
        )}
      </Loaded>
      <h3>{t.wages.payments}</h3>
      <Loaded from={payments} empty={t.wages.noPayments}>
        {(rows) => (
          <div className="ruled">
            {rows.map((p) => (
              <PaymentLine
                key={p.id}
                payment={p}
                isOwner={user.role === "OWNER"}
                onCancelled={() => {
                  payments.reload();
                  onPaid();
                }}
              />
            ))}
          </div>
        )}
      </Loaded>
      <SaveForm
        saving={saving}
        button={t.wages.savePayment}
        onSave={async () => {
          const [[, value]] = filledRows({ amount });
          await api("POST", "/worker-payments", {
            worker_id: workerId,
            payment_date: localDate(),
            amount: value,
            payment_mode: mode,
          });
          setAmount("");
          payments.reload();
          onPaid();
          return t.wages.paymentSaved(formatRupees(value));
        }}
      >
        <div className="ruled">
          <QuantityLine label={t.wages.payNow} unit="₹" value={amount} onChange={setAmount} />
        </div>
        <Picker label={t.wages.paidBy} value={mode} onChange={setMode} options={MODES.map((id) => ({ id, name: t.wages[id] }))} />
      </SaveForm>
      <WageSlip workerId={workerId} payments={payments.data} />
    </>
  );
}

/** The month in totals, to send to the worker. Loaded again when the payments change. */
function WageSlip({ workerId, payments }: { workerId: string; payments: Payment[] | undefined }) {
  const today = localDate();
  const [month, setMonth] = useState(() => usualMonth(today));
  const t = useText();
  const slip = useLoad<Slip>(`/workers/${workerId}/wage-slip?month=${month}`, payments);
  return (
    <>
      <h3>{t.slip.title}</h3>
      <Picker label={t.slip.month} value={month} onChange={setMonth} options={recentMonths(today, 12).map((id) => ({ id, name: monthName(id) }))} />
      <Loaded from={{ ...slip, data: slip.data && [slip.data] }} empty={t.slip.empty}>
        {([s]) => (isEmpty(s) ? <p className="quiet">{t.slip.empty}</p> : (
          <>
            <SlipLines slip={s} today={today} />
            <WorkDownload workerId={workerId} slip={s} />
          </>
        ))}
      </Loaded>
    </>
  );
}

/** What the worker did in the slip's month, in totals and day by day. */
export function WorkDownload({ workerId, slip }: { workerId: string; slip: Slip }) {
  const { busy, notice, save } = useSave();
  const t = useText();
  if (Number(slip.earned) === 0) return null;
  const get = async () => {
    await download(`/workers/${workerId}/monthly-work.xlsx?month=${slip.month}`, `${slip.worker_name}-${slip.month}.xlsx`);
    return null;
  };
  return (
    <>
      <button type="button" className="primary navy" disabled={busy} onClick={() => void save(get)}>
        {t.slip.workExcel}
      </button>
      {notice && <Notice notice={notice} />}
    </>
  );
}

export function SlipLines({ slip, today }: { slip: Slip; today: string }) {
  const t = useText();
  const link = whatsAppLink(slip.phone, slipText(slip, today));
  return (
    <>
      <div className="ruled">
        {slipLines(slip, today).map(([label, amount]) => (
          <Line key={label} label={label}>
            <span className="figure">{amount}</span>
          </Line>
        ))}
      </div>
      {link.includes("wa.me/?") && <p className="hint">{t.slip.pickPerson}</p>}
      <a className="primary button" href={link} target="_blank" rel="noreferrer">
        {t.slip.send}
      </a>
    </>
  );
}

/** One payment. The owner can cancel a wrong one, which stays in the list but no longer counts. */
export function PaymentLine(props: { payment: Payment; isOwner: boolean; onCancelled: () => void }) {
  const { payment: p } = props;
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const { busy, notice, save } = useSave();
  const t = useText();
  const amount = formatRupees(p.amount);
  const cancel = (event: FormEvent) => {
    event.preventDefault();
    void save(async () => {
      if (reason.trim().length < 3) throw new Error(t.wages.whyWrong);
      await api("POST", `/worker-payments/${p.id}/cancel`, { reason });
      setAsking(false);
      props.onCancelled();
      return t.wages.cancelDone(amount);
    });
  };
  return (
    <>
      <Line
        label={formatDate(p.payment_date)}
        note={
          <>
            {t.wages[p.payment_mode]}, {p.payment_number}, {t.wages.recordedBy(p.paid_by_name)}
            {p.cancelled_at && <b>{t.wages.cancelled(p.cancelled_by_name ?? "", p.cancel_reason ?? "")}</b>}
          </>
        }
      >
        <span className="figure">
          {p.cancelled_at ? <s>{amount}</s> : amount}
          {props.isOwner && !p.cancelled_at && !asking && (
            <button type="button" className="link" aria-label={t.wages.wrongPayment(amount)} onClick={() => setAsking(true)}>
              {t.wages.wrong}
            </button>
          )}
        </span>
      </Line>
      {asking && (
        <form className="cancel" onSubmit={cancel}>
          <strong>{t.wages.wrongPayment(amount)}</strong>
          <p className="hint">{t.wages.cancelHint}</p>
          <Field label={t.wages.whyWrong}>
            <input autoFocus required minLength={3} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />
          </Field>
          <Notice notice={notice} />
          <div className="buttons">
            <button type="button" disabled={busy} onClick={() => setAsking(false)}>
              {t.wages.keep}
            </button>
            <button className="strong" disabled={busy}>
              {busy ? t.saving : t.wages.cancel}
            </button>
          </div>
        </form>
      )}
    </>
  );
}
