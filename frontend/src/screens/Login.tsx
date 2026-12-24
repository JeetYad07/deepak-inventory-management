import { useState } from "react";
import { api, saveToken } from "../api";
import { useSave } from "../hooks";
import { Field, SaveForm } from "../ui";

export function Login({ onSignedIn }: { onSignedIn: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const saving = useSave();

  return (
    <div className="login">
      <h1>Factory register</h1>
      <SaveForm
        saving={saving}
        button="Sign in"
        onSave={async () => {
          const { access_token } = await api<{ access_token: string }>("POST", "/auth/login", { email, password });
          saveToken(access_token);
          onSignedIn();
          return "Signed in.";
        }}
      >
        <Field label="Email">
          <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password">
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
      </SaveForm>
    </div>
  );
}
