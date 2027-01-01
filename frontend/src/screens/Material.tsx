import { useState } from "react";
import { api } from "../api";
import { allUsed, checkHeld, filledRows, formatDate, formatNumber, groupBy, localDate, round3 } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import { useText } from "../language";
import { inUseOrTyped, withLeavers } from "../lists";
import type { HeldItem, RecipeItem, SegregationBatch, Stock } from "../types";
import { Choice, DateField, Field, Line, Loaded, Picker, QuantityLine, ReportLink, SaveForm, SizePicker, TabTitle } from "../ui";

export function Material() {
  const [part, setPart] = useState<"give" | "back" | "in">("give");
  const t = useText();
  return (
    <>
      <TabTitle tab="material" />
      <ReportLink />
      <Choice
        options={[["give", t.material.give], ["back", t.material.takeBack], ["in", t.material.addToStock]]}
        value={part}
        onChange={setPart}
      />
      {part === "give" && <Give />}
      {part === "back" && <TakeBack />}
      {part === "in" && <AddToStock />}
    </>
  );
}

function Give() {
  const { workers, allComponents, sizeKeys, products } = useMasters();
  const t = useText();
  const [date, setDate] = useState(localDate);
  const [workerId, setWorkerId] = useState("");
  const [sizeId, setSizeId] = useState("");
  const [pieces, setPieces] = useState("");
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const saving = useSave();
  const stock = useLoad<Stock[]>(sizeId ? `/inventory/components?product_size_id=${sizeId}&limit=1000` : null);
  const productId = products.find((p) => p.sizes.some((s) => s.id === sizeId))?.id;
  const recipe = useLoad<RecipeItem[]>(sizeId ? `/products/${productId}/sizes/${sizeId}/recipe` : null);

  const fill = (text: string) => {
    setPieces(text);
    const count = Number(text);
    if (!recipe.data || !(count > 0)) return;
    setQuantities(
      Object.fromEntries(recipe.data.map((i) => [i.component_id, String(round3(Number(i.quantity_per_piece) * count))])),
    );
  };
  const changeSize = (id: string) => {
    setSizeId(id);
    setPieces("");
    setQuantities({});
  };

  return (
    <SaveForm
      saving={saving}
      button={t.material.giveButton}
      onSave={async () => {
        const issue = await api<{ issue_number: string }>("POST", "/material-issues", {
          ...sizeKeys(sizeId),
          worker_id: workerId,
          issue_date: date,
          items: filledRows(quantities).map(([component_id, quantity_issued]) => ({ component_id, quantity_issued })),
        });
        setQuantities({});
        setPieces("");
        stock.reload();
        return t.material.given(issue.issue_number);
      }}
    >
      <DateField label={t.date} value={date} onChange={setDate} />
      <Picker label={t.worker} value={workerId} onChange={setWorkerId} options={workers} />
      <SizePicker value={sizeId} onChange={changeSize} />
      {!!recipe.data?.length && (
        <Field label={t.material.fillForPieces}>
          <input inputMode="numeric" value={pieces} onChange={(e) => fill(e.target.value)} />
        </Field>
      )}
      {sizeId && (
        <Loaded from={stock} empty={t.material.noStockForSize}>
          {(rows) => (
            <div className="ruled">
              {allComponents
                .filter((c) => rows.some((r) => r.component_id === c.id) || c.id in quantities)
                .map((c) => {
                  const row = rows.find((r) => r.component_id === c.id);
                  return (
                    <QuantityLine
                      key={c.id}
                      label={c.is_active ? c.name : t.noLongerUsed(c.name)}
                      note={t.material.inStock(formatNumber(row?.quantity ?? 0))}
                      unit={row?.unit ?? c.default_unit}
                      value={quantities[c.id] ?? ""}
                      onChange={(v) => setQuantities({ ...quantities, [c.id]: v })}
                    />
                  );
                })}
            </div>
          )}
        </Loaded>
      )}
    </SaveForm>
  );
}

function TakeBack() {
  const { workers } = useMasters();
  const t = useText();
  const [workerId, setWorkerId] = useState("");
  const held = useLoad<{ items: HeldItem[] }>(workerId ? `/workers/${workerId}/material-balance` : null);
  const allHeld = useLoad<Parameters<typeof withLeavers>[1]>("/reports/worker-held-stock", workers);
  const groups = held.data && groupBy(held.data.items, (i) => i.material_issue_id);

  return (
    <>
      <div className="panel">
        <Picker
          label={t.worker}
          value={workerId}
          options={withLeavers(workers, allHeld.data ?? [], t.material.hasLeft)}
          onChange={setWorkerId}
        />
      </div>
      {workerId && (
        <Loaded from={{ ...held, data: groups }} empty={t.material.notHolding}>
          {(issues) => (
            <div className="tiles">
              {issues.map(([issueId, items]) => (
                <HeldIssue key={issueId} issueId={issueId} items={items} onSaved={held.reload} />
              ))}
            </div>
          )}
        </Loaded>
      )}
    </>
  );
}

const MOVEMENTS = [["CONSUMPTION", "used"], ["RETURN", "returned"], ["SCRAP", "scrap"]] as const;

function HeldIssue(props: { issueId: string; items: HeldItem[]; onSaved: () => void }) {
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const saving = useSave();
  const t = useText();
  const [first] = props.items;
  return (
    <section className="entry">
      <h2>
        {t.sizeOf(first.product_name, first.size_name)}
      </h2>
      <SaveForm
        saving={saving}
        button={t.material.saveBack}
        onSave={async () => {
          const rows = filledRows(quantities);
          checkHeld(props.items, quantities);
          await api("POST", `/material-issues/${props.issueId}/returns`, {
            return_date: localDate(),
            items: rows.map(([key, quantity]) => {
              const [material_issue_item_id, movement_type] = key.split("|");
              return { material_issue_item_id, movement_type, quantity };
            }),
          });
          setQuantities({});
          props.onSaved();
          return rows.some(([key]) => key.endsWith("|RETURN")) ? t.material.backSaved : t.material.usedSaved;
        }}
      >
        <div className="buttons">
          <button type="button" onClick={() => setQuantities(allUsed(props.items, quantities))}>
            {t.material.allUsed}
          </button>
        </div>
        {props.items.map((item) => (
          <fieldset key={item.material_issue_item_id} className="ruled">
            <legend>
              {item.component_name}
              <small>
                {t.material.withWorker(`${formatNumber(item.outstanding)} ${item.unit.toLowerCase()}`)}
              </small>
            </legend>
            {MOVEMENTS.map(([type, name]) => {
              const key = `${item.material_issue_item_id}|${type}`;
              return (
                <QuantityLine
                  key={key}
                  label={t.material[name]}
                  unit={item.unit}
                  value={quantities[key] ?? ""}
                  onChange={(v) => setQuantities({ ...quantities, [key]: v })}
                />
              );
            })}
          </fieldset>
        ))}
      </SaveForm>
    </section>
  );
}

function AddToStock() {
  const { allComponents, sizeKeys } = useMasters();
  const t = useText();
  const [date, setDate] = useState(localDate);
  const [sizeId, setSizeId] = useState("");
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const saving = useSave();
  const batches = useLoad<SegregationBatch[]>("/segregation-batches?limit=1000");
  const drafts = batches.data?.filter((b) => b.status === "DRAFT");

  return (
    <>
      <SaveForm
        saving={saving}
        button={t.material.saveCount}
        onSave={async () => {
          const size = sizeKeys(sizeId);
          const batch = await api<SegregationBatch>("POST", "/segregation-batches", {
            segregation_date: date,
            items: filledRows(quantities).map(([component_id, quantity]) => ({ ...size, component_id, quantity })),
          });
          setQuantities({});
          batches.reload();
          return t.material.countSaved(batch.batch_number);
        }}
      >
        <DateField label={t.material.sortedOn} value={date} onChange={setDate} />
        <SizePicker value={sizeId} onChange={setSizeId} />
        <div className="ruled">
          {inUseOrTyped(allComponents, quantities).map((c) => (
            <QuantityLine
              key={c.id}
              label={c.is_active ? c.name : t.noLongerUsed(c.name)}
              unit={c.default_unit}
              value={quantities[c.id] ?? ""}
              onChange={(v) => setQuantities({ ...quantities, [c.id]: v })}
            />
          ))}
        </div>
      </SaveForm>
      <h2>{t.material.waiting}</h2>
      <Loaded from={{ ...batches, data: drafts }} empty={t.material.noneWaiting}>
        {(rows) => (
          <div className="tiles">
            {rows.map((b) => (
              <Draft key={b.id} batch={b} onConfirmed={batches.reload} />
            ))}
          </div>
        )}
      </Loaded>
    </>
  );
}

function Draft({ batch, onConfirmed }: { batch: SegregationBatch; onConfirmed: () => void }) {
  const { sizeLabel, componentName } = useMasters();
  const t = useText();
  const saving = useSave();
  return (
    <section className="entry">
      <h3>
        {batch.batch_number}
        <small>{formatDate(batch.segregation_date)}</small>
      </h3>
      <div className="ruled">
        {batch.items.map((i) => (
          <Line key={i.id} label={componentName(i.component_id)} note={sizeLabel(i.product_size_id)}>
            <span className="figure">
              {formatNumber(i.quantity)} <span className="unit">{i.unit.toLowerCase()}</span>
            </span>
          </Line>
        ))}
      </div>
      <SaveForm
        saving={saving}
        button={t.material.addToStock}
        onSave={async () => {
          await api("POST", `/segregation-batches/${batch.id}/confirm`);
          onConfirmed();
          return t.material.added(batch.batch_number);
        }}
      >
        {null}
      </SaveForm>
    </section>
  );
}
