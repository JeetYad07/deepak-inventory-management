import { useState } from "react";
import { api } from "../api";
import { filledRows, formatDate, formatNumber, groupBy, localDate, round3 } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import type { HeldItem, RecipeItem, SegregationBatch, Stock } from "../types";
import { Choice, DateField, Field, Line, Loaded, Notice, Picker, QuantityLine, SaveForm, SizePicker } from "../ui";

export function Material() {
  const [part, setPart] = useState<"give" | "back" | "in">("give");
  return (
    <>
      <h1>Material</h1>
      <Choice
        options={[["give", "Give to worker"], ["back", "Take back"], ["in", "Add to stock"]]}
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
  const { workers, components, sizeKeys, products } = useMasters();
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
      button="Give material"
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
        return `Material given. Issue number ${issue.issue_number}.`;
      }}
    >
      <DateField label="Date" value={date} onChange={setDate} />
      <Picker label="Worker" value={workerId} onChange={setWorkerId} options={workers} />
      <SizePicker value={sizeId} onChange={changeSize} />
      {!!recipe.data?.length && (
        <Field label="Fill in material for this many pieces (optional)">
          <input inputMode="numeric" value={pieces} onChange={(e) => fill(e.target.value)} />
        </Field>
      )}
      {sizeId && (
        <Loaded from={stock} empty="Nothing in stock for this size. Add it to stock first.">
          {(rows) => (
            <div className="ruled">
              {components
                .filter((c) => rows.some((r) => r.component_id === c.id) || quantities[c.id])
                .map((c) => {
                  const row = rows.find((r) => r.component_id === c.id);
                  return (
                    <QuantityLine
                      key={c.id}
                      label={c.name}
                      note={`${formatNumber(row?.quantity ?? 0)} in stock`}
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
  const [workerId, setWorkerId] = useState("");
  const [saved, setSaved] = useState("");
  const held = useLoad<{ items: HeldItem[] }>(workerId ? `/workers/${workerId}/material-balance` : null);
  const groups = held.data && groupBy(held.data.items, (i) => i.material_issue_id);

  return (
    <>
      <Picker
        label="Worker"
        value={workerId}
        options={workers}
        onChange={(id) => {
          setWorkerId(id);
          setSaved("");
        }}
      />
      <Notice notice={saved ? { kind: "ok", text: saved } : null} />
      {workerId && (
        <Loaded from={{ ...held, data: groups }} empty="This worker is not holding any material.">
          {(issues) =>
            issues.map(([issueId, items]) => (
              <HeldIssue
                key={issueId}
                issueId={issueId}
                items={items}
                onSaved={(text) => {
                  setSaved(text);
                  held.reload();
                }}
              />
            ))
          }
        </Loaded>
      )}
    </>
  );
}

const MOVEMENTS = [["CONSUMPTION", "Used"], ["RETURN", "Returned"], ["SCRAP", "Scrap"]] as const;

function HeldIssue(props: { issueId: string; items: HeldItem[]; onSaved: (text: string) => void }) {
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const saving = useSave();
  const [first] = props.items;
  return (
    <section className="entry">
      <h2>
        {first.product_name}, size {first.size_name}
      </h2>
      <SaveForm
        saving={saving}
        button="Save used and returned"
        onSave={async () => {
          await api("POST", `/material-issues/${props.issueId}/returns`, {
            return_date: localDate(),
            items: filledRows(quantities).map(([key, quantity]) => {
              const [material_issue_item_id, movement_type] = key.split("|");
              return { material_issue_item_id, movement_type, quantity };
            }),
          });
          setQuantities({});
          props.onSaved("Saved. Returned material is back in stock.");
          return "Saved.";
        }}
      >
        {props.items.map((item) => (
          <fieldset key={item.material_issue_item_id} className="ruled">
            <legend>
              {item.component_name}
              <small>
                {formatNumber(item.outstanding)} {item.unit.toLowerCase()} with worker
              </small>
            </legend>
            {MOVEMENTS.map(([type, label]) => {
              const key = `${item.material_issue_item_id}|${type}`;
              return (
                <QuantityLine
                  key={key}
                  label={label}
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
  const { components, sizeKeys } = useMasters();
  const [date, setDate] = useState(localDate);
  const [sizeId, setSizeId] = useState("");
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const saving = useSave();
  const batches = useLoad<SegregationBatch[]>("/segregation-batches?limit=1000");
  const [added, setAdded] = useState("");
  const drafts = batches.data?.filter((b) => b.status === "DRAFT");

  return (
    <>
      <SaveForm
        saving={saving}
        button="Save sorted count"
        onSave={async () => {
          const size = sizeKeys(sizeId);
          const batch = await api<SegregationBatch>("POST", "/segregation-batches", {
            segregation_date: date,
            items: filledRows(quantities).map(([component_id, quantity]) => ({ ...size, component_id, quantity })),
          });
          setQuantities({});
          batches.reload();
          return `${batch.batch_number} saved. Check it below, then add it to stock.`;
        }}
      >
        <DateField label="Sorted on" value={date} onChange={setDate} />
        <SizePicker value={sizeId} onChange={setSizeId} />
        <div className="ruled">
          {components.map((c) => (
            <QuantityLine
              key={c.id}
              label={c.name}
              unit={c.default_unit}
              value={quantities[c.id] ?? ""}
              onChange={(v) => setQuantities({ ...quantities, [c.id]: v })}
            />
          ))}
        </div>
      </SaveForm>
      <h2>Waiting to be added</h2>
      <Notice notice={added ? { kind: "ok", text: added } : null} />
      <Loaded from={{ ...batches, data: drafts }} empty="Every sorted count has been added to stock.">
        {(rows) => rows.map((b) => (
          <Draft
            key={b.id}
            batch={b}
            onConfirmed={() => {
              setAdded(`${b.batch_number} added to stock.`);
              batches.reload();
            }}
          />
        ))}
      </Loaded>
    </>
  );
}

function Draft({ batch, onConfirmed }: { batch: SegregationBatch; onConfirmed: () => void }) {
  const { sizeLabel, componentName } = useMasters();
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
        button="Add to stock"
        onSave={async () => {
          await api("POST", `/segregation-batches/${batch.id}/confirm`);
          onConfirmed();
          return "Added to stock.";
        }}
      >
        {null}
      </SaveForm>
    </section>
  );
}
