import { useState } from "react";
import { api } from "../../api";
import { filledRows, localDate, typedRows } from "../../helpers";
import { useLoad, useMasters, useSave } from "../../hooks";
import { useText } from "../../language";
import type { Component, Product, RecipeItem, SetupSummary, Size } from "../../types";
import { Field, Loaded, QuantityLine, SaveForm, TextField } from "../../ui";
import { OnOffButton, SetupList, useRefresh } from "./SetupList";

type Quantities = Record<string, string>;

/** Materials in use, plus any switched-off one the recipe already has, so saving cannot drop it. */
export const recipeRows = (components: Component[], quantities: Quantities) =>
  components.filter((c) => c.is_active || c.id in quantities);

export const recipeItems = (quantities: Quantities) =>
  typedRows(quantities).map(([component_id, quantity_per_piece]) => ({ component_id, quantity_per_piece }));

const toQuantities = (items: RecipeItem[]): Quantities =>
  Object.fromEntries(items.map((i) => [i.component_id, String(Number(i.quantity_per_piece))]));

export function Products() {
  const t = useText();
  const products = useLoad<Product[]>("/products?limit=1000");
  const summary = useLoad<SetupSummary>(`/setup/summary?today=${localDate()}`);
  const refresh = useRefresh(() => {
    products.reload();
    summary.reload();
  });
  const missing = summary.data?.sizes_without_materials ?? [];
  return (
    <Loaded from={{ ...products, data: products.data && [products.data] }} empty="">
      {([rows]) => (
        <SetupList
          rows={rows}
          addLabel={t.setup.addProduct}
          empty={t.setup.noProducts}
          isOff={(p) => !p.is_active}
          note={(p) => {
            const count = p.sizes.filter((s) => missing.includes(s.id)).length;
            if (count) return <span className="short">{t.setup.sizesNoMaterials(count)}</span>;
            return p.sizes.filter((s) => s.is_active).map((s) => s.size_name).join(", ");
          }}
          addForm={() => <NewProduct onSaved={refresh} />}
          editForm={(p) => <EditProduct product={p} products={rows} missing={missing} onSaved={refresh} />}
        />
      )}
    </Loaded>
  );
}

function NewProduct({ onSaved }: { onSaved: () => void }) {
  const t = useText();
  const [name, setName] = useState("");
  const [sizes, setSizes] = useState("");
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.setup.save}
      onSave={async () => {
        const initial_sizes = sizes.split(",").map((s) => s.trim()).filter(Boolean);
        const saved = await api<Product>("POST", "/products", { name, initial_sizes });
        setName("");
        setSizes("");
        onSaved();
        return t.setup.productSaved(saved.name);
      }}
    >
      <TextField label={t.setup.name} value={name} onChange={setName} />
      <TextField label={t.setup.sizes} value={sizes} onChange={setSizes} />
      <p className="hint">{t.setup.sizesHint}</p>
    </SaveForm>
  );
}

function EditProduct(props: { product: Product; products: Product[]; missing: string[]; onSaved: () => void }) {
  const { product, products, missing, onSaved } = props;
  const t = useText();
  const [name, setName] = useState(product.name);
  const saving = useSave();
  const path = `/products/${product.id}`;
  return (
    <>
      <SaveForm
        saving={saving}
        button={t.setup.save}
        onSave={async () => {
          const saved = await api<Product>("PUT", path, { name });
          onSaved();
          return t.setup.saved(saved.name);
        }}
      >
        <TextField label={t.setup.name} value={name} onChange={setName} />
      </SaveForm>
      <OnOffButton path={path} isActive={product.is_active} onSaved={onSaved} />
      <h3>{t.setup.sizes}</h3>
      <SetupList
        rows={product.sizes.map((s) => ({ ...s, name: s.size_name }))}
        addLabel={t.setup.addSize}
        empty={t.setup.noSizes}
        isOff={(s) => !s.is_active}
        note={(s) => missing.includes(s.id) && <span className="short">{t.setup.noMaterials}</span>}
        addForm={() => <SizeForm path={`${path}/sizes`} onSaved={onSaved} />}
        editForm={(s) => (
          <>
            <Recipe product={product} size={s} products={products} onSaved={onSaved} />
            <h3>{t.setup.sizeDetails}</h3>
            <SizeForm path={`${path}/sizes/${s.id}`} size={s} onSaved={onSaved} />
            <OnOffButton path={`${path}/sizes/${s.id}`} isActive={s.is_active} onSaved={onSaved} />
          </>
        )}
      />
    </>
  );
}

function SizeForm({ path, size, onSaved }: { path: string; size?: Size; onSaved: () => void }) {
  const t = useText();
  const [name, setName] = useState(size?.size_name ?? "");
  const [weight, setWeight] = useState(size?.piece_weight_grams ? String(Number(size.piece_weight_grams)) : "");
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.setup.save}
      onSave={async () => {
        const piece_weight_grams = weight.trim() ? filledRows({ weight })[0][1] : null;
        const saved = await api<Size>(size ? "PUT" : "POST", path, { size_name: name, piece_weight_grams });
        if (!size) {
          setName("");
          setWeight("");
        }
        onSaved();
        return t.setup.saved(saved.size_name);
      }}
    >
      <TextField label={t.setup.sizeName} value={name} onChange={setName} maxLength={50} />
      <Field label={t.setup.weight}>
        <input inputMode="decimal" autoComplete="off" value={weight} onChange={(e) => setWeight(e.target.value)} />
      </Field>
      <p className="hint">{t.setup.weightHint}</p>
    </SaveForm>
  );
}

function Recipe(props: { product: Product; size: Size; products: Product[]; onSaved: () => void }) {
  const t = useText();
  const path = `/products/${props.product.id}/sizes/${props.size.id}/recipe`;
  const recipe = useLoad<RecipeItem[]>(path);
  return (
    <>
      <h3>{t.setup.recipe}</h3>
      <Loaded from={{ ...recipe, data: recipe.data && [recipe.data] }} empty="">
        {([items]) => <RecipeForm {...props} path={path} saved={items} />}
      </Loaded>
    </>
  );
}

function RecipeForm(props: { size: Size; products: Product[]; path: string; saved: RecipeItem[]; onSaved: () => void }) {
  const t = useText();
  const { allComponents } = useMasters();
  const [quantities, setQuantities] = useState(() => toQuantities(props.saved));
  const saving = useSave();
  const copying = useSave();
  const rows = recipeRows(allComponents, quantities);
  const copy = (address: string) =>
    copying.save(async () => {
      setQuantities(toQuantities(await api<RecipeItem[]>("GET", address)));
      return null;
    });
  if (rows.length === 0) return <p className="quiet">{t.setup.materialsFirst}</p>;
  return (
    <SaveForm
      saving={saving}
      button={t.setup.saveRecipe}
      onSave={async () => {
        await api("PUT", props.path, { items: recipeItems(quantities) });
        props.onSaved();
        return t.setup.recipeSaved(props.size.size_name);
      }}
    >
      <Field label={t.setup.copy}>
        <select value="" disabled={copying.busy} onChange={(e) => copy(e.target.value)}>
          <option value="">{t.choose}</option>
          {props.products.flatMap((p) =>
            p.sizes
              .filter((s) => s.id !== props.size.id)
              .map((s) => (
                <option key={s.id} value={`/products/${p.id}/sizes/${s.id}/recipe`}>
                  {t.sizeOf(p.name, s.size_name)}
                </option>
              )),
          )}
        </select>
      </Field>
      {copying.notice && <p className="notice error">{copying.notice.text}</p>}
      <div className="ruled">
        {rows.map((c) => (
          <QuantityLine
            key={c.id}
            label={c.name}
            note={!c.is_active && t.setup.off}
            unit={c.default_unit}
            value={quantities[c.id] ?? ""}
            onChange={(v) => setQuantities((now) => ({ ...now, [c.id]: v }))}
          />
        ))}
      </div>
    </SaveForm>
  );
}
