import { useState } from "react";
import { api } from "../api";
import { filledRows, formatNumber, groupBy } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import { useText } from "../language";
import type { Section } from "../pages";
import type { Adjustment, Stock as StockRow } from "../types";
import { Choice, Field, Line, Loaded, Notice, Picker, QuantityLine, SaveForm, SizePicker, TabTitle } from "../ui";

export function Stock({ section }: { section?: Section }) {
  const [part, setPart] = useState<"stock" | "corrections">(section === "corrections" ? "corrections" : "stock");
  const t = useText();
  return (
    <>
      <TabTitle tab="stock" />
      <Choice options={[["stock", t.stock.inStock], ["corrections", t.stock.corrections]]} value={part} onChange={setPart} />
      {part === "stock" ? <InStock /> : <Corrections />}
    </>
  );
}

function InStock() {
  const t = useText();
  const stock = useLoad<StockRow[]>("/inventory/components?limit=1000");
  return (
    <Loaded from={stock} empty={t.stock.empty}>
      {(rows) => (
        <div className="tiles small">
          {groupBy(rows, (r) => r.product_size_id).map(([sizeId, items]) => (
            <SizeStock key={sizeId} items={items} />
          ))}
        </div>
      )}
    </Loaded>
  );
}

/** What is left of each material for one size. */
export function SizeStock({ items }: { items: StockRow[] }) {
  const t = useText();
  return (
    <section className="entry">
      <h2>{t.sizeOf(items[0].product_name, items[0].size_name)}</h2>
      <div className="ruled">
        {items.map((i) => (
          <Line key={i.id} label={i.component_name}>
            <span className={Number(i.quantity) > 0 ? "figure" : "figure short"}>
              {formatNumber(i.quantity)} <span className="unit">{i.unit.toLowerCase()}</span>
            </span>
          </Line>
        ))}
      </div>
    </section>
  );
}

function Corrections() {
  const { components, sizeKeys } = useMasters();
  const t = useText();
  const [sizeId, setSizeId] = useState("");
  const [componentId, setComponentId] = useState("");
  const [counted, setCounted] = useState("");
  const [reason, setReason] = useState("");
  const saving = useSave();
  const list = useLoad<Adjustment[]>("/stock-adjustments?limit=100");

  return (
    <>
      <p className="hint">{t.stock.hint}</p>
      <SaveForm
        saving={saving}
        button={t.stock.send}
        onSave={async () => {
          // A count of zero is valid here
          const count = counted.trim();
          if (!count || (Number(count) !== 0 && !filledRows({ count }))) throw new Error(t.stock.enterCount);
          const sent = await api<Adjustment>("POST", "/stock-adjustments", {
            ...sizeKeys(sizeId),
            component_id: componentId,
            physical_quantity: count,
            reason,
          });
          setCounted("");
          setReason("");
          list.reload();
          return t.stock.sent(sent.adjustment_number);
        }}
      >
        <SizePicker value={sizeId} onChange={setSizeId} />
        <Picker label={t.component} value={componentId} onChange={setComponentId} options={components} />
        <div className="ruled">
          <QuantityLine
            label={t.stock.counted}
            unit={components.find((c) => c.id === componentId)?.default_unit}
            value={counted}
            onChange={setCounted}
          />
        </div>
        <Field label={t.stock.reason}>
          <input required minLength={3} value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
      </SaveForm>
      <h2>{t.stock.sentList}</h2>
      <Loaded from={list} empty={t.stock.noneSent}>
        {(rows) => (
          <div className="tiles">
            {rows.map((a) => (
              <Correction key={a.id} item={a} onChanged={list.reload} />
            ))}
          </div>
        )}
      </Loaded>
    </>
  );
}

function Correction({ item, onChanged }: { item: Adjustment; onChanged: () => void }) {
  const { user, sizeLabel, componentName } = useMasters();
  const { busy, notice, save } = useSave();
  const t = useText();
  const act = (action: "approve" | "reject") =>
    save(async () => {
      await api("POST", `/stock-adjustments/${item.id}/${action}`, action === "reject" ? {} : undefined);
      onChanged();
      return action === "approve" ? t.stock.approved : t.stock.rejected;
    });
  return (
    <section className="entry">
      <h3>
        {componentName(item.component_id)}
        <small>{sizeLabel(item.product_size_id)}</small>
      </h3>
      <p>
        {t.stock.compare(formatNumber(item.system_quantity), formatNumber(item.physical_quantity))} {item.reason}
      </p>
      <p className={`status ${item.status.toLowerCase()}`}>
        {t.stock[item.status]} <small>{item.adjustment_number}</small>
      </p>
      <Notice notice={notice} />
      {item.status === "PENDING" && user.role === "OWNER" && (
        <div className="buttons">
          <button type="button" disabled={busy} onClick={() => act("reject")}>
            {t.stock.reject}
          </button>
          <button type="button" className="strong" disabled={busy} onClick={() => act("approve")}>
            {t.stock.approve}
          </button>
        </div>
      )}
    </section>
  );
}
