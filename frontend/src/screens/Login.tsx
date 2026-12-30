import { useState } from "react";
import { api, saveToken } from "../api";
import { useSave } from "../hooks";
import { FactoryIcon } from "../icons";
import { useText } from "../language";
import { GuideLink, LanguageSwitch, LoginNameField, PasswordField, SaveForm, Video } from "../ui";

const KEYBOARD_KEY = "factory-register-keyboard";

function usedLetters(): boolean {
  try {
    return localStorage.getItem(KEYBOARD_KEY) === "letters";
  } catch {
    return false;
  }
}

function rememberKeyboard(letters: boolean) {
  try {
    localStorage.setItem(KEYBOARD_KEY, letters ? "letters" : "numbers");
  } catch {
    // The keypad then opens first every time
  }
}

export function Login({ onSignedIn }: { onSignedIn: () => void }) {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [letters, setLetters] = useState(usedLetters);
  const saving = useSave();
  const t = useText();

  return (
    <div className="login">
      <h1>
        <FactoryIcon />
        Factory register
      </h1>
      <section className="panel">
        <h2>{t.guide.video}</h2>
        <Video />
      </section>
      <SaveForm
        saving={saving}
        button={t.signIn}
        onSave={async () => {
          // The server calls this field email, but takes a login name too
          const { access_token } = await api<{ access_token: string }>("POST", "/auth/login", { email: login, password });
          saveToken(access_token);
          rememberKeyboard(letters);
          onSignedIn();
          return null;
        }}
      >
        <LoginNameField label={t.account.loginOrEmail} value={login} onChange={setLogin} />
        <div>
          <PasswordField
            label={t.password}
            value={password}
            onChange={setPassword}
            autoComplete="current-password"
            keypad={!letters}
          />
          <button type="button" className="link" onClick={() => setLetters(!letters)}>
            {letters ? t.account.numbers : t.account.letters}
          </button>
        </div>
      </SaveForm>
      <LanguageSwitch />
      <GuideLink to="login" />
    </div>
  );
}
