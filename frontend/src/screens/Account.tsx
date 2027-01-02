import { useState } from "react";
import { api, saveToken } from "../api";
import { guideUrl } from "../guide";
import { useLoad, useMasters, useSave } from "../hooks";
import { useLanguage, useText } from "../language";
import type { Supervisor, User } from "../types";
import { Field, Loaded, LoginNameField, PageTitle, PasswordField, Picker, SaveForm, Video } from "../ui";

export function Account({ onSignOut }: { onSignOut: () => void }) {
  const { user } = useMasters();
  const language = useLanguage();
  const t = useText();
  const [login, setLogin] = useState(user.username ?? user.email ?? "");
  return (
    <>
      <PageTitle guide="account">{t.account.title}</PageTitle>
      <div className="tiles">
        <section className="panel">
          <p>
            <strong>{user.full_name}</strong>
            <br />
            <small>{login}</small>
          </p>
          <button type="button" className="primary" onClick={onSignOut}>
            {t.signOut}
          </button>
          {user.role === "OWNER" && (
            <a className="primary button navy" href="#/setup">
              {t.setup.title}
            </a>
          )}
          <a className="link" href={guideUrl("full-guide", language)} target="_blank" rel="noreferrer">
            {t.guide.full}
          </a>
        </section>
        <section className="panel">
          <h2>{t.guide.video}</h2>
          <Video />
        </section>
        <section className="panel">
          <h2>{t.guide.pages.video}</h2>
          <Video pages />
        </section>
        {user.role === "OWNER" && (
          <>
            <section className="panel">
              <h2>{t.account.supervisorLogin}</h2>
              <SupervisorLogin />
            </section>
            <section className="panel">
              <h2>{t.account.myName}</h2>
              <MyLoginName current={user.username ?? ""} onSaved={setLogin} />
            </section>
          </>
        )}
        <section className="panel">
          <h2>{t.account.change}</h2>
          <ChangePassword login={login} hint={user.role === "OWNER" ? t.account.ownerHint : t.account.pinHint} />
        </section>
      </div>
    </>
  );
}

/** Tells the phone's password manager whose password this form saves. */
const SavedFor = ({ login }: { login: string }) => (
  <input type="text" autoComplete="username" value={login} readOnly hidden />
);

function ChangePassword({ login, hint }: { login: string; hint: string }) {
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
      <SavedFor login={login} />
      <PasswordField label={t.account.current} value={current} onChange={setCurrent} autoComplete="current-password" />
      <PasswordField label={t.account.next} value={next} onChange={setNext} autoComplete="new-password" />
      <p className="hint">{hint}</p>
    </SaveForm>
  );
}

function MyLoginName({ current, onSaved }: { current: string; onSaved: (login: string) => void }) {
  const [name, setName] = useState(current);
  const saving = useSave();
  const t = useText();
  return (
    <SaveForm
      saving={saving}
      button={t.account.saveName}
      onSave={async () => {
        const { username } = await api<{ username: string }>("PUT", "/auth/me/username", { username: name });
        setName(username);
        onSaved(username);
        return t.account.nameSaved(username);
      }}
    >
      <LoginNameField value={name} onChange={setName} />
    </SaveForm>
  );
}

const NEW = "new";

function SupervisorLogin() {
  const [id, setId] = useState(NEW);
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [pin, setPin] = useState("");
  const [canPay, setCanPay] = useState(false);
  const saving = useSave();
  const t = useText();
  const supervisors = useLoad<Supervisor[]>("/auth/supervisors");
  const isNew = id === NEW;

  const choose = (next: string) => {
    setId(next);
    setFullName("");
    const chosen = supervisors.data?.find((s) => s.id === next);
    setUsername(chosen?.username ?? "");
    setCanPay(chosen?.can_pay ?? false);
    setPin("");
  };
  const onSave = async () => {
    const saved = isNew
      ? await api<User>("POST", "/auth/supervisors", { full_name: fullName, username, password: pin, can_pay: canPay })
      : await api<User>("PUT", `/auth/supervisors/${id}`, { username, can_pay: canPay, ...(pin && { password: pin }) });
    choose(NEW);
    supervisors.reload();
    return t.account.supervisorSaved(saved.full_name, saved.username ?? "");
  };

  return (
    // Wrapped, because an empty list still needs the form
    <Loaded from={{ ...supervisors, data: supervisors.data && [supervisors.data] }} empty="">
      {([list]) => (
        <SaveForm saving={saving} button={t.account.saveLogin} onSave={onSave}>
          <Picker
            label={t.account.supervisor}
            value={id}
            onChange={choose}
            options={[
              { id: NEW, name: t.account.newSupervisor },
              ...list.map((s) => ({ id: s.id, name: `${s.full_name} (${s.username ?? s.email})` })),
            ]}
          />
          {isNew && (
            <Field label={t.account.fullName}>
              <input required maxLength={255} autoComplete="off" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </Field>
          )}
          <LoginNameField value={username} onChange={setUsername} autoComplete="off" />
          <PasswordField
            label={isNew ? t.account.pin : t.account.newPin}
            value={pin}
            onChange={setPin}
            autoComplete="new-password"
            keypad
            optional={!isNew}
          />
          <p className="hint">{t.account.pinHint}</p>
          <label className="check">
            <input type="checkbox" checked={canPay} onChange={(e) => setCanPay(e.target.checked)} />
            <span>
              {t.account.canPay}
              <small>{t.account.canPayHint}</small>
            </span>
          </label>
        </SaveForm>
      )}
    </Loaded>
  );
}
