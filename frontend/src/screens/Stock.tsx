import { useState } from "react";
import { api } from "../api";
import { filledRows, formatNumber, groupBy } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import type { Adjustment, Stock as StockRow } from "../types";
import { Choice, Field, Line, Loaded, Notice, Picker, QuantityLine, SaveForm, SizePicker } from "../ui";

export function Stock() {
  const [part, setPart] = useState<"stock" | "corrections">("stock");
  return (
    <>
      <h1>Stock</h1>
      <Choice options={[["stock", "In stock"], ["corrections", "Corrections"]]} value={part} onChange={setPart} />
      {part === "stock" ? <InStock /> : <Corrections />}
    </>
  );
}

function InStock() {
  const stock = useLoad<StockRow[]>("/inventory/components?limit=1000");
  return (
    <Loaded from={stock} empty="Nothing in stock yet. Use Add to stock under Material.">
      {(rows) =>
        groupBy(rows, (r) => r.product_size_id).map(([sizeId, items]) => (
          <section key={sizeId} className="entry">
            <h2>
              {items[0].product_name}, size {items[0].size_name}
            </h2>
            <div className="ruled">
              {items.map((i) => (
                <Line key={i.id} label={i.component_name}>
                  <span className="figure">
                    {formatNumber(i.quantity)} <span className="unit">{i.unit.toLowerCase()}</span>
                  </span>
                </Line>
              ))}
            </div>
          </section>
        ))
      }
    </Loaded>
  );
}

function Corrections() {
  const { components, sizeKeys } = useMasters();
  const [sizeId, setSizeId] = useState("");
  const [componentId, setComponentId] = useState("");
  const [counted, setCounted] = useState("");
  const [reason, setReason] = useState("");
  const saving = useSave();
  const list = useLoad<Adjustment[]>("/stock-adjustments?limit=100");

  return (
    <>
      <p className="hint">If the counted stock is different from the register, send the real count to the owner.</p>
      <SaveForm
        saving={saving}
        button="Send to owner"
        onSave={async () => {
          // A count of zero is valid here
          const count = counted.trim();
          if (!count || (Number(count) !== 0 && !filledRows({ count }))) throw new Error("Enter the counted quantity.");
          const sent = await api<Adjustment>("POST", "/stock-adjustments", {
            ...sizeKeys(sizeId),
            component_id: componentId,
            physical_quantity: count,
            reason,
          });
          setCounted("");
          setReason("");
          list.reload();
          return `${sent.adjustment_number} sent. Stock changes when the owner approves it.`;
        }}
      >
        <SizePicker value={sizeId} onChange={setSizeId} />
        <Picker label="Component" value={componentId} onChange={setComponentId} options={components} />
        <div className="ruled">
          <QuantityLine
            label="Counted"
            unit={components.find((c) => c.id === componentId)?.default_unit}
            value={counted}
            onChange={setCounted}
          />
        </div>
        <Field label="Reason">
          <input required minLength={3} value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
      </SaveForm>
      <h2>Sent corrections</h2>
      <Loaded from={list} empty="No corrections sent yet.">
        {(rows) => rows.map((a) => <Correction key={a.id} item={a} onChanged={list.reload} />)}
      </Loaded>
    </>
  );
}

const STATUS = { PENDING: "Waiting for owner", APPROVED: "Approved", REJECTED: "Rejected" };

function Correction({ item, onChanged }: { item: Adjustment; onChanged: () => void }) {
  const { user, sizeLabel, componentName } = useMasters();
  const { busy, notice, save } = useSave();
  const act = (action: "approve" | "reject") =>
    save(async () => {
      await api("POST", `/stock-adjustments/${item.id}/${action}`, action === "reject" ? {} : undefined);
      onChanged();
      return action === "approve" ? "Approved." : "Rejected.";
    });
  return (
    <section className="entry">
      <h3>
        {componentName(item.component_id)}
        <small>{sizeLabel(item.product_size_id)}</small>
      </h3>
      <p>
        Register said {formatNumber(item.system_quantity)}, counted {formatNumber(item.physical_quantity)}. {item.reason}
      </p>
      <p className={`status ${item.status.toLowerCase()}`}>
        {STATUS[item.status]} <small>{item.adjustment_number}</small>
      </p>
      <Notice notice={notice} />
      {item.status === "PENDING" && user.role === "OWNER" && (
        <div className="buttons">
          <button type="button" disabled={busy} onClick={() => act("reject")}>
            Reject
          </button>
          <button type="button" className="strong" disabled={busy} onClick={() => act("approve")}>
            Approve
          </button>
        </div>
      )}
    </section>
  );
}
