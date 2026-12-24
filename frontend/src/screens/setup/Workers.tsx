import { useState } from "react";
import { api } from "../../api";
import { useLoad, useSave } from "../../hooks";
import { useText } from "../../language";
import { labelSameNames } from "../../lists";
import type { SetupWorker } from "../../types";
import { Field, Loaded, SaveForm, TextField } from "../../ui";
import { ActionButton, SetupList, useRefresh } from "./SetupList";

export function Workers() {
  const t = useText();
  const workers = useLoad<SetupWorker[]>("/workers?limit=1000");
  const refresh = useRefresh(workers.reload);
  // Wrapped, because an empty list still needs its Add button
  return (
    <Loaded from={{ ...workers, data: workers.data && [workers.data] }} empty="">
      {([rows]) => (
        <SetupList
          rows={labelSameNames(rows)}
          addLabel={t.setup.addWorker}
          empty={t.setup.noWorkers}
          isOff={(w) => w.status === "INACTIVE"}
          note={(w) => w.phone}
          addForm={() => <WorkerForm onSaved={refresh} />}
          editForm={(w) => (
            <>
              {/* The list may show a code beside the name; the form must not save it */}
              <WorkerForm worker={rows.find((row) => row.id === w.id)} onSaved={refresh} />
              <ActionButton
                label={w.status === "ACTIVE" ? t.setup.left : t.setup.cameBack}
                method="PUT"
                path={`/workers/${w.id}`}
                body={{ status: w.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" }}
                done={w.status === "ACTIVE" ? t.setup.hasLeft : t.setup.isBack}
                onSaved={refresh}
              />
            </>
          )}
        />
      )}
    </Loaded>
  );
}

export function WorkerForm({ worker, onSaved }: { worker?: SetupWorker; onSaved: () => void }) {
  const t = useText();
  const [name, setName] = useState(worker?.name ?? "");
  const [phone, setPhone] = useState(worker?.phone ?? "");
  const saving = useSave();
  return (
    <SaveForm
      saving={saving}
      button={t.setup.save}
      onSave={async () => {
        // An emptied phone goes as "", because the server skips null
        const body = { name, phone: phone.trim() };
        const saved = await api<SetupWorker>(worker ? "PUT" : "POST", worker ? `/workers/${worker.id}` : "/workers", body);
        if (!worker) {
          setName("");
          setPhone("");
        }
        onSaved();
        return t.setup.saved(saved.name);
      }}
    >
      <TextField label={t.setup.name} value={name} onChange={setName} />
      <Field label={t.setup.phone}>
        <input type="tel" maxLength={20} autoComplete="off" value={phone} onChange={(e) => setPhone(e.target.value)} />
      </Field>
    </SaveForm>
  );
}
