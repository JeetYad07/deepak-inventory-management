import { useState } from "react";
import { api } from "../api";
import { filledRows, formatDate, formatNumber, formatRupees, localDate } from "../helpers";
import { useLoad, useSave } from "../hooks";
import type { Earnings, EarningsRow, Payment } from "../types";
import { Line, Loaded, Picker, QuantityLine, SaveForm } from "../ui";

const MODES = [
  { id: "CASH", name: "Cash" },
  { id: "UPI", name: "UPI" },
  { id: "BANK_TRANSFER", name: "Bank transfer" },
  { id: "CHEQUE", name: "Cheque" },
];

export function Wages() {
  const [openId, setOpenId] = useState("");
  const report = useLoad<EarningsRow[]>("/reports/worker-earnings");
  return (
    <>
      <h1>Wages</h1>
      <Loaded from={report} empty="No workers yet. The owner can add them.">
        {(rows) =>
          rows.map((w) => {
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
                    {w.worker_name}
                    <small>
                      Earned {formatRupees(w.total_earned)}, paid {formatRupees(w.total_paid)}
                    </small>
                  </span>
                  <span className="figure">
                    {formatRupees(Math.abs(balance))}
                    <small>{balance < 0 ? "paid in advance" : "to pay"}</small>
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
  const earnings = useLoad<Earnings>(`/workers/${workerId}/earnings`);
  const payments = useLoad<Payment[]>(`/workers/${workerId}/payments`);
  return (
    <>
      <h3>Work done</h3>
      <Loaded from={{ ...earnings, data: earnings.data?.breakdown_by_operation }} empty="No work saved yet.">
        {(rows) => (
          <div className="ruled">
            {rows.map((r) => (
              <Line key={r.work_type_id} label={r.work_type_name} note={`${formatNumber(r.total_quantity)} pcs`}>
                <span className="figure">{formatRupees(r.total_amount)}</span>
              </Line>
            ))}
          </div>
        )}
      </Loaded>
      <h3>Payments</h3>
      <Loaded from={payments} empty="No payments yet.">
        {(rows) => (
          <div className="ruled">
            {rows.map((p) => (
              <Line
                key={p.id}
                label={formatDate(p.payment_date)}
                note={`${MODES.find((m) => m.id === p.payment_mode)?.name}, ${p.payment_number}`}
              >
                <span className="figure">{formatRupees(p.amount)}</span>
              </Line>
            ))}
          </div>
        )}
      </Loaded>
      <SaveForm
        saving={saving}
        button="Save payment"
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
          return `Payment of ${formatRupees(value)} saved.`;
        }}
      >
        <div className="ruled">
          <QuantityLine label="Pay now" unit="₹" value={amount} onChange={setAmount} />
        </div>
        <Picker label="Paid by" value={mode} onChange={setMode} options={MODES} />
      </SaveForm>
    </>
  );
}
