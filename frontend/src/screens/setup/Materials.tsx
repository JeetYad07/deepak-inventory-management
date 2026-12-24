import { useState } from "react";
import { api } from "../../api";
import { useLoad, useSave } from "../../hooks";
import { useText } from "../../language";
import type { Component } from "../../types";
import { Loaded, Picker, SaveForm, TextField } from "../../ui";
import { OnOffButton, SetupList, useRefresh } from "./SetupList";

const UNITS = ["PCS", "KG", "GRAM", "METER", "LITRE"];

export function Materials() {
  const t = useText();
  const materials = useLoad<Component[]>("/components?limit=1000");
  const refresh = useRefresh(materials.reload);
  return (
    <Loaded from={{ ...materials, data: materials.data && [materials.data] }} empty="">
      {([rows]) => (
        <SetupList
          rows={rows}
          addLabel={t.setup.addMaterial}
          empty={t.setup.noMaterialsYet}
          isOff={(m) => !m.is_active}
          note={(m) => m.default_unit.toLowerCase()}
          addForm={() => <MaterialForm onSaved={refresh} />}
          editForm={(m) => (
            <>
              <MaterialForm item={m} onSaved={refresh} />
              <OnOffButton path={`/components/${m.id}`} isActive={m.is_active} onSaved={refresh} />
            </>
          )}
        />
      )}
    </Loaded>
  );
}

export function MaterialForm({ item, onSaved }: { item?: Component; onSaved: () => void }) {
  const t = useText();
  const [name, setName] = useState(item?.name ?? "");
  const [unit, setUnit] = useState("PCS");
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.setup.save}
      onSave={async () => {
        const saved = item
          ? await api<Component>("PUT", `/components/${item.id}`, { name })
          : await api<Component>("POST", "/components", { name, default_unit: unit });
        if (!item) setName("");
        onSaved();
        return t.setup.saved(saved.name);
      }}
    >
      <TextField label={t.setup.name} value={name} onChange={setName} />
      {item ? (
        <p className="hint">{t.setup.unitFixed(item.default_unit.toLowerCase())}</p>
      ) : (
        <Picker
          label={t.setup.unit}
          value={unit}
          onChange={setUnit}
          options={UNITS.map((id) => ({ id, name: id.toLowerCase() }))}
        />
      )}
    </SaveForm>
  );
}
