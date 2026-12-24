import { useState } from "react";
import { api } from "../api";
import { filledRows, formatDate, formatNumber, localDate, piecesToCheck, round3 } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import type { PackingRecord, ProductionBatch, Requirement } from "../types";
import { Choice, DateField, Line, Loaded, QuantityLine, SaveForm, SizePicker } from "../ui";

export function Production() {
  const [part, setPart] = useState<"batches" | "new" | "check">("batches");
  return (
    <>
      <h1>Production</h1>
      <Choice
        options={[["batches", "Batches"], ["new", "New batch"], ["check", "Is there enough?"]]}
        value={part}
        onChange={setPart}
      />
      {part === "batches" && <Batches />}
      {part === "new" && <NewBatch />}
      {part === "check" && <MaterialCheck />}
    </>
  );
}

function Batches() {
  const batches = useLoad<ProductionBatch[]>("/production-batches?limit=100");
  return (
    <Loaded from={batches} empty="No batches yet. Start with New batch.">
      {(rows) => rows.map((b) => <Batch key={b.id} batch={b} onChanged={batches.reload} />)}
    </Loaded>
  );
}

function Batch({ batch, onChanged }: { batch: ProductionBatch; onChanged: () => void }) {
  const [open, setOpen] = useState<"" | "quality" | "pack">("");
  const total = (key: "accepted_quantity" | "rejected_quantity") =>
    batch.quality_records.reduce((sum, q) => sum + Number(q[key]), 0);
  const toCheck = piecesToCheck(batch.total_produced_quantity, batch.quality_records);
  const accepted = total("accepted_quantity");
  const toggle = (part: typeof open) => setOpen(open === part ? "" : part);

  return (
    <section className="entry">
      <h2>
        {batch.product_name}, size {batch.size_name}
        <small>
          {batch.batch_number}, {formatDate(batch.production_date)}
        </small>
      </h2>
      <dl className="counts">
        <div>
          <dt>Made</dt>
          <dd>{formatNumber(batch.total_produced_quantity)}</dd>
        </div>
        <div>
          <dt>Accepted</dt>
          <dd>{formatNumber(accepted)}</dd>
        </div>
        <div>
          <dt>Rejected</dt>
          <dd>{formatNumber(total("rejected_quantity"))}</dd>
        </div>
        <div className={toCheck > 0 ? "waiting" : undefined}>
          <dt>To check</dt>
          <dd>{formatNumber(toCheck)}</dd>
        </div>
      </dl>
      <div className="buttons">
        {toCheck > 0 && (
          <button type="button" aria-expanded={open === "quality"} onClick={() => toggle("quality")}>
            Check quality
          </button>
        )}
        {accepted > 0 && (
          <button type="button" aria-expanded={open === "pack"} onClick={() => toggle("pack")}>
            Pack bags
          </button>
        )}
      </div>
      {open === "quality" && toCheck > 0 && <QualityCheck batch={batch} toCheck={toCheck} onSaved={onChanged} />}
      {open === "pack" && <Pack batch={batch} />}
    </section>
  );
}

function QualityCheck({ batch, toCheck, onSaved }: { batch: ProductionBatch; toCheck: number; onSaved: () => void }) {
  const [values, setValues] = useState<Record<string, string>>({});
  const saving = useSave();
  const line = (key: string, label: string, note?: string) => (
    <QuantityLine
      label={label}
      note={note}
      unit="pcs"
      value={values[key] ?? ""}
      onChange={(v) => setValues({ ...values, [key]: v })}
    />
  );
  return (
    <SaveForm
      saving={saving}
      button="Save quality check"
      onSave={async () => {
        const counts = Object.fromEntries(filledRows(values));
        const pending = round3(toCheck - Object.values(counts).reduce((sum, v) => sum + Number(v), 0));
        if (pending < 0) throw new Error(`Only ${formatNumber(toCheck)} pieces are left to check.`);
        await api("POST", `/production-batches/${batch.id}/quality-check`, {
          inspection_date: localDate(),
          accepted_quantity: counts.accepted ?? "0",
          rejected_quantity: counts.rejected ?? "0",
          rework_quantity: counts.rework ?? "0",
          pending_inspection_quantity: String(pending),
        });
        setValues({});
        onSaved();
        return "Quality check saved.";
      }}
    >
      <p className="hint">Enter only the pieces checked now. The rest stay under To check.</p>
      <div className="ruled">
        {line("accepted", "Accepted")}
        {line("rejected", "Rejected")}
        {line("rework", "Needs rework", "Check these again later")}
      </div>
    </SaveForm>
  );
}

function Pack({ batch }: { batch: ProductionBatch }) {
  const [bags, setBags] = useState("");
  const [weight, setWeight] = useState("25");
  const saving = useSave();
  const packed = useLoad<PackingRecord[]>(`/packing-records?production_batch_id=${batch.id}&limit=1000`);
  const sum = (key: "number_of_bags" | "total_packed_weight_kg") =>
    packed.data?.reduce((total, p) => total + Number(p[key]), 0) ?? 0;

  return (
    <SaveForm
      saving={saving}
      button="Save packed bags"
      onSave={async () => {
        if (!/^[1-9]\d*$/.test(bags.trim())) throw new Error("Enter the number of bags as a whole number.");
        const [[, weight_per_bag_kg]] = filledRows({ weight });
        await api("POST", "/packing-records", {
          product_id: batch.product_id,
          product_size_id: batch.product_size_id,
          production_batch_id: batch.id,
          number_of_bags: Number(bags),
          weight_per_bag_kg,
          packing_date: localDate(),
        });
        setBags("");
        packed.reload();
        return "Bags saved.";
      }}
    >
      <p className="hint">
        {packed.error ??
          (packed.data
            ? `Bags packed so far: ${formatNumber(sum("number_of_bags"))}, weighing ${formatNumber(sum("total_packed_weight_kg"))} kg.`
            : "Loading")}
      </p>
      <div className="ruled">
        <QuantityLine label="Bags" value={bags} onChange={setBags} />
        <QuantityLine label="Weight of one bag" unit="kg" value={weight} onChange={setWeight} />
      </div>
    </SaveForm>
  );
}

function NewBatch() {
  const { sizeKeys } = useMasters();
  const [date, setDate] = useState(localDate);
  const [sizeId, setSizeId] = useState("");
  const [made, setMade] = useState("");
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button="Save batch"
      onSave={async () => {
        const [[, total_produced_quantity]] = filledRows({ made });
        const batch = await api<ProductionBatch>("POST", "/production-batches", {
          ...sizeKeys(sizeId),
          production_date: date,
          total_produced_quantity,
        });
        setMade("");
        return `${batch.batch_number} saved. It is now waiting for a quality check.`;
      }}
    >
      <DateField label="Date" value={date} onChange={setDate} />
      <SizePicker value={sizeId} onChange={setSizeId} />
      <div className="ruled">
        <QuantityLine label="Pieces made" unit="pcs" value={made} onChange={setMade} />
      </div>
    </SaveForm>
  );
}

function MaterialCheck() {
  const { sizeKeys } = useMasters();
  const [sizeId, setSizeId] = useState("");
  const [pieces, setPieces] = useState("");
  const [result, setResult] = useState<Requirement | null>(null);
  const saving = useSave();
  return (
    <>
      <SaveForm
        saving={saving}
        button="Check material"
        onSave={async () => {
          setResult(null);
          const { product_id } = sizeKeys(sizeId);
          const [[, quantity]] = filledRows({ pieces });
          const found = await api<Requirement>(
            "GET",
            `/products/${product_id}/sizes/${sizeId}/material-requirement?quantity=${quantity}`,
          );
          setResult(found);
          return found.can_produce
            ? `Enough material for ${formatNumber(quantity)} pieces.`
            : `Not enough material for ${formatNumber(quantity)} pieces. See what is short below.`;
        }}
      >
        <SizePicker value={sizeId} onChange={setSizeId} />
        <div className="ruled">
          <QuantityLine label="Pieces to make" unit="pcs" value={pieces} onChange={setPieces} />
        </div>
      </SaveForm>
      {result && (
        <div className="ruled result">
          {result.items.map((i) => (
            <Line
              key={i.component_id}
              label={i.component_name}
              note={`Needs ${formatNumber(i.required)}. ${formatNumber(i.in_warehouse)} in stock, ${formatNumber(i.with_workers)} with workers.`}
            >
              {Number(i.shortage) > 0 ? (
                <span className="figure short">{formatNumber(i.shortage)} short</span>
              ) : (
                <span className="figure enough">Enough</span>
              )}
            </Line>
          ))}
        </div>
      )}
    </>
  );
}
