import { useState } from "react";
import { api } from "../api";
import { filledRows, formatDate, formatNumber, localDate, piecesToCheck, round3 } from "../helpers";
import { useLoad, useMasters, useSave } from "../hooks";
import { useText } from "../language";
import type { PackingRecord, ProductionBatch, Requirement } from "../types";
import { Choice, DateField, Line, Loaded, Notice, QuantityLine, SaveForm, SizePicker, TabTitle } from "../ui";

export function Production() {
  const [part, setPart] = useState<"batches" | "new" | "check">("batches");
  const t = useText();
  return (
    <>
      <TabTitle tab="production" />
      <Choice
        options={[["batches", t.production.batches], ["new", t.production.newBatch], ["check", t.production.enough]]}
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
  const t = useText();
  return (
    <Loaded from={batches} empty={t.production.noBatches}>
      {(rows) => (
        <div className="tiles">
          {rows.map((b) => (
            <Batch key={b.id} batch={b} onChanged={batches.reload} />
          ))}
        </div>
      )}
    </Loaded>
  );
}

export function Batch({ batch, onChanged }: { batch: ProductionBatch; onChanged: () => void }) {
  const [open, setOpen] = useState<"" | "quality" | "pack">("");
  const t = useText();
  const total = (key: "accepted_quantity" | "rejected_quantity") =>
    batch.quality_records.reduce((sum, q) => sum + Number(q[key]), 0);
  const toCheck = piecesToCheck(batch.total_produced_quantity, batch.quality_records);
  const accepted = total("accepted_quantity");
  const rejected = total("rejected_quantity");
  const toggle = (part: typeof open) => setOpen(open === part ? "" : part);

  return (
    <section className="entry">
      <h2>
        {t.sizeOf(batch.product_name, batch.size_name)}
        <small>
          {batch.batch_number}, {formatDate(batch.production_date)}
        </small>
      </h2>
      <dl className="counts">
        <div>
          <dt>{t.production.made}</dt>
          <dd>{formatNumber(batch.total_produced_quantity)}</dd>
        </div>
        <div className={accepted > 0 ? "good" : undefined}>
          <dt>{t.production.accepted}</dt>
          <dd>{formatNumber(accepted)}</dd>
        </div>
        <div className={rejected > 0 ? "bad" : undefined}>
          <dt>{t.production.rejected}</dt>
          <dd>{formatNumber(rejected)}</dd>
        </div>
        <div className={toCheck > 0 ? "waiting" : undefined}>
          <dt>{t.production.toCheck}</dt>
          <dd>{formatNumber(toCheck)}</dd>
        </div>
      </dl>
      <div className="buttons">
        {toCheck > 0 && (
          <button type="button" aria-expanded={open === "quality"} onClick={() => toggle("quality")}>
            {t.production.checkQuality}
          </button>
        )}
        {accepted > 0 && (
          <button type="button" aria-expanded={open === "pack"} onClick={() => toggle("pack")}>
            {t.production.packBags}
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
  const t = useText();
  const line = (key: string, label: string, note?: string) => (
    <QuantityLine
      label={label}
      note={note}
      unit={t.pieces}
      value={values[key] ?? ""}
      onChange={(v) => setValues({ ...values, [key]: v })}
    />
  );
  return (
    <SaveForm
      saving={saving}
      button={t.production.saveCheck}
      onSave={async () => {
        const counts = Object.fromEntries(filledRows(values));
        const pending = round3(toCheck - Object.values(counts).reduce((sum, v) => sum + Number(v), 0));
        if (pending < 0) throw new Error(t.production.onlyLeft(formatNumber(toCheck)));
        await api("POST", `/production-batches/${batch.id}/quality-check`, {
          inspection_date: localDate(),
          accepted_quantity: counts.accepted ?? "0",
          rejected_quantity: counts.rejected ?? "0",
          rework_quantity: counts.rework ?? "0",
          pending_inspection_quantity: String(pending),
        });
        setValues({});
        onSaved();
        return t.production.checkSaved;
      }}
    >
      <p className="hint">{t.production.checkHint}</p>
      <div className="ruled">
        {line("accepted", t.production.accepted)}
        {line("rejected", t.production.rejected)}
        {line("rework", t.production.rework, t.production.reworkNote)}
      </div>
    </SaveForm>
  );
}

function Pack({ batch }: { batch: ProductionBatch }) {
  const [bags, setBags] = useState("");
  const [weight, setWeight] = useState("25");
  const saving = useSave();
  const t = useText();
  const packed = useLoad<PackingRecord[]>(`/packing-records?production_batch_id=${batch.id}&limit=1000`);
  const sum = (key: "number_of_bags" | "total_packed_weight_kg") =>
    packed.data?.reduce((total, p) => total + Number(p[key]), 0) ?? 0;

  return (
    <SaveForm
      saving={saving}
      button={t.production.saveBags}
      onSave={async () => {
        if (!/^[1-9]\d*$/.test(bags.trim())) throw new Error(t.production.wholeBags);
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
        return t.production.bagsSaved;
      }}
    >
      <p className="hint">
        {packed.error ??
          (packed.data
            ? t.production.packedSoFar(formatNumber(sum("number_of_bags")), formatNumber(sum("total_packed_weight_kg")))
            : t.loading)}
      </p>
      <div className="ruled">
        <QuantityLine label={t.production.bags} value={bags} onChange={setBags} />
        <QuantityLine label={t.production.bagWeight} unit="kg" value={weight} onChange={setWeight} />
      </div>
    </SaveForm>
  );
}

function NewBatch() {
  const { sizeKeys } = useMasters();
  const t = useText();
  const [date, setDate] = useState(localDate);
  const [sizeId, setSizeId] = useState("");
  const [made, setMade] = useState("");
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.production.saveBatch}
      onSave={async () => {
        const [[, total_produced_quantity]] = filledRows({ made });
        const batch = await api<ProductionBatch>("POST", "/production-batches", {
          ...sizeKeys(sizeId),
          production_date: date,
          total_produced_quantity,
        });
        setMade("");
        return t.production.batchSaved(batch.batch_number);
      }}
    >
      <DateField label={t.date} value={date} onChange={setDate} />
      <SizePicker value={sizeId} onChange={setSizeId} />
      <div className="ruled">
        <QuantityLine label={t.production.piecesMade} unit={t.pieces} value={made} onChange={setMade} />
      </div>
    </SaveForm>
  );
}

function MaterialCheck() {
  const { sizeKeys } = useMasters();
  const t = useText();
  const [sizeId, setSizeId] = useState("");
  const [pieces, setPieces] = useState("");
  const [result, setResult] = useState<{ found: Requirement; pieces: string } | null>(null);
  const saving = useSave();
  return (
    <>
      <SaveForm
        saving={saving}
        button={t.production.checkMaterial}
        onSave={async () => {
          setResult(null);
          const { product_id } = sizeKeys(sizeId);
          const [[, quantity]] = filledRows({ pieces });
          const found = await api<Requirement>(
            "GET",
            `/products/${product_id}/sizes/${sizeId}/material-requirement?quantity=${quantity}`,
          );
          setResult({ found, pieces: quantity });
          return null;
        }}
      >
        <SizePicker value={sizeId} onChange={setSizeId} />
        <div className="ruled">
          <QuantityLine label={t.production.piecesToMake} unit={t.pieces} value={pieces} onChange={setPieces} />
        </div>
      </SaveForm>
      {result && <MaterialResult result={result.found} pieces={result.pieces} />}
    </>
  );
}

export function MaterialResult({ result, pieces }: { result: Requirement; pieces: string }) {
  const t = useText();
  const count = formatNumber(pieces);
  return (
    <>
      <Notice
        notice={
          result.can_produce
            ? { kind: "ok", text: t.production.enoughFor(count) }
            : { kind: "error", text: t.production.notEnoughFor(count) }
        }
      />
      <div className="ruled result">
        {result.items.map((i) => (
          <Line
            key={i.component_id}
            label={i.component_name}
            note={t.production.needs(formatNumber(i.required), formatNumber(i.in_warehouse), formatNumber(i.with_workers))}
          >
            {Number(i.shortage) > 0 ? (
              <span className="figure short">{t.production.short(formatNumber(i.shortage))}</span>
            ) : (
              <span className="figure enough">{t.production.isEnough}</span>
            )}
          </Line>
        ))}
      </div>
    </>
  );
}
