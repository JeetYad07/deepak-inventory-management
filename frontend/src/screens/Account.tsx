import { useState } from "react";
import { api, saveToken } from "../api";
import { useLoad, useMasters, useSave } from "../hooks";
import { useText } from "../language";
import type { Supervisor } from "../types";
import { Loaded, PasswordField, Picker, SaveForm } from "../ui";

export function Account({ onSignOut }: { onSignOut: () => void }) {
  const { user } = useMasters();
  const t = useText();
  return (
    <>
      <h1>{t.account.title}</h1>
      <p>
        {user.full_name}
        <br />
        <small>{user.email}</small>
      </p>
      <button type="button" className="primary" onClick={onSignOut}>
        {t.signOut}
      </button>
      <h2>{t.account.change}</h2>
      <ChangePassword email={user.email} />
      {user.role === "OWNER" && (
        <>
          <h2>{t.account.supervisorPassword}</h2>
          <SupervisorPassword />
        </>
      )}
    </>
  );
}

/** Tells the phone's password manager whose password this form saves. */
const SavedFor = ({ email }: { email: string }) => (
  <input type="email" autoComplete="username" value={email} readOnly hidden />
);

function ChangePassword({ email }: { email: string }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const saving = useSave();
  const t = useText();
  return (
    <SaveForm
      saving={saving}
      button={t.account.save}
      onSave={async () => {
        const { access_token } = await api<{ access_token: string }>("POST", "/auth/change-password", {
          current_password: current,
          new_password: next,
        });
        // The old sign-in stopped working with the old password
        saveToken(access_token);
        setCurrent("");
        setNext("");
        return t.account.changed;
      }}
    >
      <SavedFor email={email} />
      <PasswordField label={t.account.current} value={current} onChange={setCurrent} autoComplete="current-password" />
      <PasswordField label={t.account.next} value={next} onChange={setNext} autoComplete="new-password" />
      <p className="hint">{t.account.hint}</p>
    </SaveForm>
  );
}

function SupervisorPassword() {
  const [id, setId] = useState("");
  const [next, setNext] = useState("");
  const saving = useSave();
  const t = useText();
  const supervisors = useLoad<Supervisor[]>("/auth/supervisors");
  return (
    <Loaded from={supervisors} empty={t.account.noSupervisors}>
      {(rows) => {
        const chosen = rows.find((s) => s.id === id);
        return (
          <SaveForm
            saving={saving}
            button={t.account.save}
            onSave={async () => {
              await api("POST", `/auth/users/${id}/password`, { new_password: next });
              setNext("");
              return t.account.supervisorChanged(chosen?.full_name ?? "");
            }}
          >
            <Picker
              label={t.account.supervisor}
              value={id}
              onChange={setId}
              options={rows.map((s) => ({ id: s.id, name: `${s.full_name} (${s.email})` }))}
            />
            <SavedFor email={chosen?.email ?? ""} />
            <PasswordField label={t.account.next} value={next} onChange={setNext} autoComplete="new-password" />
          </SaveForm>
        );
      }}
    </Loaded>
  );
}
