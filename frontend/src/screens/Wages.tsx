import { useState } from "react";
import { api } from "../api";
import { filledRows, formatDate, formatNumber, formatRupees, localDate } from "../helpers";
import { useLoad, useSave } from "../hooks";
import { useText } from "../language";
import { labelSameNames } from "../lists";
import type { Earnings, EarningsRow, Payment } from "../types";
import { Line, Loaded, Picker, QuantityLine, SaveForm, TabTitle } from "../ui";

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
            const balance = Number(w.outstanding_balance);
            return (
              <section key={w.worker_id} className="entry">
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
                  <span className="figure">
                    {formatRupees(Math.abs(balance))}
                    <small>{balance < 0 ? t.wages.advance : t.wages.toPay}</small>
                  </span>
                </button>
                {openId === w.worker_id && <WorkerWages workerId={w.worker_id} onPaid={report.reload} />}
              </section>
            );
          })
        }
      </Loaded>
    </>
  );
}

function WorkerWages({ workerId, onPaid }: { workerId: string; onPaid: () => void }) {
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState("CASH");
  const saving = useSave();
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
              <Line
                key={p.id}
                label={formatDate(p.payment_date)}
                note={`${t.wages[p.payment_mode]}, ${p.payment_number}, ${t.wages.recordedBy(p.paid_by_name)}`}
              >
                <span className="figure">{formatRupees(p.amount)}</span>
              </Line>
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
    </>
  );
}
