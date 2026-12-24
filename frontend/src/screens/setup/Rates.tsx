import { useState } from "react";
import { api } from "../../api";
import { filledRows, formatDate, formatRupees, localDate } from "../../helpers";
import { useLoad, useMasters, useSave } from "../../hooks";
import { useText } from "../../language";
import type { Product, SetupWorkType, WorkRate } from "../../types";
import { DateField, Field, Line, Loaded, SaveForm, TextField } from "../../ui";
import { ActionButton, OnOffButton, SetupList, useRefresh } from "./SetupList";

type Scope = { product_id: string | null; product_size_id: string | null };

const NORMAL: Scope = { product_id: null, product_size_id: null };
const sameScope = (a: Scope, b: Scope) => a.product_id === b.product_id && a.product_size_id === b.product_size_id;

/** The server's own choice: the latest rate that has started, and of two the one saved last. */
export function currentRate(rates: WorkRate[], scope: Scope, today: string): WorkRate | undefined {
  const order = (r: WorkRate) => `${r.effective_from} ${r.created_at}`;
  return rates
    .filter((r) => r.is_active && r.effective_from <= today && sameScope(r, scope))
    .reduce<WorkRate | undefined>((best, r) => (best && order(best) >= order(r) ? best : r), undefined);
}

/** What a size falls back to when its own rate ends: its product's rate, or undefined for the normal one. */
export const rateBehind = (rates: WorkRate[], scope: Scope, today: string) =>
  scope.product_size_id ? currentRate(rates, { ...scope, product_size_id: null }, today) : undefined;

export function scopeInUse(products: Product[], scope: Scope): boolean {
  if (!scope.product_id) return true;
  const product = products.find((p) => p.id === scope.product_id && p.is_active);
  if (!product || !scope.product_size_id) return !!product;
  return product.sizes.some((s) => s.id === scope.product_size_id && s.is_active);
}

export function Rates() {
  const t = useText();
  const workTypes = useLoad<SetupWorkType[]>("/work-types?limit=1000");
  const rates = useLoad<WorkRate[]>("/work-rates");
  const refresh = useRefresh(() => {
    workTypes.reload();
    rates.reload();
  });
  const data = workTypes.data && rates.data && [{ workTypes: workTypes.data, rates: rates.data }];
  const reload = () => {
    workTypes.reload();
    rates.reload();
  };
  return (
    <Loaded from={{ data, error: workTypes.error ?? rates.error, reload }} empty="">
      {([all]) => (
        <SetupList
          rows={all.workTypes}
          addLabel={t.setup.addWork}
          empty={t.setup.noWork}
          isOff={(w) => !w.is_active}
          note={(w) => {
            const rate = currentRate(all.rates.filter((r) => r.work_type_id === w.id), NORMAL, localDate());
            return rate ? t.setup.perPiece(formatRupees(rate.rate)) : <span className="short">{t.setup.noRate}</span>;
          }}
          addForm={() => <NewWork onSaved={refresh} />}
          editForm={(w) => <EditWork work={w} rates={all.rates.filter((r) => r.work_type_id === w.id)} onSaved={refresh} />}
        />
      )}
    </Loaded>
  );
}

function RateField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const t = useText();
  return (
    <Field label={t.setup.rate}>
      <input required inputMode="decimal" autoComplete="off" value={value} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );
}

const typedRate = (rate: string) => filledRows({ rate })[0][1];

function NewWork({ onSaved }: { onSaved: () => void }) {
  const t = useText();
  const [name, setName] = useState("");
  const [rate, setRate] = useState("");
  // Kept when only the rate failed, so trying again does not add the work twice
  const [added, setAdded] = useState<SetupWorkType | null>(null);
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.setup.save}
      onSave={async () => {
        const amount = typedRate(rate);
        let work = added;
        if (work) {
          if (work.name !== name.trim()) await api("PUT", `/work-types/${work.id}`, { name });
        } else {
          work = await api<SetupWorkType>("POST", "/work-types", { name });
          setAdded(work);
          onSaved();
        }
        await api("POST", "/work-rates", { work_type_id: work.id, rate: amount, effective_from: localDate() });
        setAdded(null);
        setName("");
        setRate("");
        onSaved();
        return t.setup.saved(name.trim());
      }}
    >
      <TextField label={t.setup.workName} value={name} onChange={setName} />
      <RateField value={rate} onChange={setRate} />
    </SaveForm>
  );
}

function EditWork({ work, rates, onSaved }: { work: SetupWorkType; rates: WorkRate[]; onSaved: () => void }) {
  const t = useText();
  const [name, setName] = useState(work.name);
  const saving = useSave();
  const path = `/work-types/${work.id}`;
  return (
    <>
      <RateForm work={work} rates={rates} onSaved={onSaved} />
      <h3>{t.setup.workName}</h3>
      <SaveForm
        saving={saving}
        button={t.setup.save}
        onSave={async () => {
          const saved = await api<SetupWorkType>("PUT", path, { name });
          onSaved();
          return t.setup.saved(saved.name);
        }}
      >
        <TextField label={t.setup.name} value={name} onChange={setName} />
      </SaveForm>
      <OnOffButton path={path} isActive={work.is_active} onSaved={onSaved} />
    </>
  );
}

export function RateForm({ work, rates, onSaved }: { work: SetupWorkType; rates: WorkRate[]; onSaved: () => void }) {
  const t = useText();
  const { products, sizeLabel } = useMasters();
  const [chosen, setChosen] = useState("|");
  const [rate, setRate] = useState("");
  const [from, setFrom] = useState(localDate);
  const saving = useSave();

  const today = localDate();
  const [productId, sizeId] = chosen.split("|");
  const scope: Scope = { product_id: productId || null, product_size_id: sizeId || null };
  const inUse = scopeInUse(products, scope);
  const isOwn = inUse && scope.product_id !== null;
  const active = rates.filter((r) => r.is_active);
  const here = active.filter((r) => sameScope(r, scope));
  const now = currentRate(here, scope, today);
  const scopeName = (s: Scope) => {
    if (s.product_size_id) return sizeLabel(s.product_size_id);
    return products.find((p) => p.id === s.product_id)?.name ?? t.setup.normalRate;
  };
  const own = [...new Map(active.filter((r) => r.product_id && scopeInUse(products, r)).map((r) => [`${r.product_id}|${r.product_size_id ?? ""}`, r]))];

  const behind = rateBehind(active, scope, today);
  const behindTexts = behind && ([scopeName(behind), formatRupees(behind.rate)] as const);

  return (
    <>
      <SaveForm
        saving={saving}
        button={t.setup.saveRate}
        onSave={async () => {
          const saved = await api<WorkRate>("POST", "/work-rates", {
            work_type_id: work.id,
            ...scope,
            rate: typedRate(rate),
            effective_from: from,
          });
          setRate("");
          onSaved();
          return t.setup.rateSaved(formatRupees(saved.rate), formatDate(from));
        }}
      >
        <Field label={t.setup.rateFor}>
          <select required value={inUse ? chosen : ""} onChange={(e) => setChosen(e.target.value)}>
            <option value="" disabled>
              {t.choose}
            </option>
            <option value="|">{t.setup.normalRate}</option>
            {products
              .filter((p) => p.is_active)
              .map((p) => (
                <optgroup key={p.id} label={p.name}>
                  <option value={`${p.id}|`}>{t.setup.allSizes(p.name)}</option>
                  {p.sizes
                    .filter((s) => s.is_active)
                    .map((s) => (
                      <option key={s.id} value={`${p.id}|${s.id}`}>
                        {t.sizeOf(p.name, s.size_name)}
                      </option>
                    ))}
                </optgroup>
              ))}
          </select>
        </Field>
        {here.length > 0 && (
          <div className="ruled">
            {here.map((r) => (
              <Line key={r.id} label={r === now ? t.setup.rateNow : t.setup.startsOn(formatDate(r.effective_from))} note={r === now && t.setup.startsOn(formatDate(r.effective_from))}>
                <span className={r === now ? "figure" : "quiet"}>{formatRupees(r.rate)}</span>
              </Line>
            ))}
          </div>
        )}
        <RateField value={rate} onChange={setRate} />
        <DateField label={t.setup.from} value={from} onChange={setFrom} />
        <p className="hint">{t.setup.rateHint}</p>
      </SaveForm>
      {here
        .filter((r) => r.effective_from > today)
        .map((r) => (
          <ActionButton
            key={r.id}
            label={t.setup.removeComing(formatRupees(r.rate), formatDate(r.effective_from))}
            method="PUT"
            path={`/work-rates/${r.id}`}
            body={{ is_active: false }}
            done={t.setup.rateRemoved}
            onSaved={onSaved}
          />
        ))}
      {isOwn && here.length > 0 && (
        <ActionButton
          key={chosen}
          label={behindTexts ? t.setup.useProduct(...behindTexts) : t.setup.useNormal}
          method="POST"
          path="/work-rates/end-own"
          body={{ work_type_id: work.id, ...scope }}
          done={behindTexts ? t.setup.productAgain(...behindTexts) : t.setup.normalAgain}
          onSaved={onSaved}
        />
      )}
      {own.length > 0 && (
        <>
          <h3>{t.setup.ownRates}</h3>
          <div className="ruled">
            {own.map(([key, r]) => (
              <button key={key} type="button" className="line opener" onClick={() => setChosen(key)}>
                <span className="line-name">{scopeName(r)}</span>
                <span className="figure">{formatRupees((currentRate(active, r, today) ?? r).rate)}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </>
  );
}
