import { useState } from "react";
import { api, saveToken } from "../api";
import { useSave } from "../hooks";
import { useText } from "../language";
import { Field, LanguageSwitch, SaveForm } from "../ui";

export function Login({ onSignedIn }: { onSignedIn: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const saving = useSave();
  const t = useText();

  return (
    <div className="login">
      <h1>Factory register</h1>
      <SaveForm
        saving={saving}
        button={t.signIn}
        onSave={async () => {
          const { access_token } = await api<{ access_token: string }>("POST", "/auth/login", { email, password });
          saveToken(access_token);
          onSignedIn();
          return t.signedIn;
        }}
      >
        <Field label={t.email}>
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label={t.password}>
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
      </SaveForm>
      <LanguageSwitch />
    </div>
  );
}
