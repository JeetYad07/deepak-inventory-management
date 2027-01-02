import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { guideUrl, PAGES_VIDEO, VIDEO, type Guide } from "./guide";
import { useMasters, type useSave } from "./hooks";
import { ArrowIcon, EyeIcon, Tick, type Tab } from "./icons";
import { setLanguage, useLanguage, useText } from "./language";

export function LanguageSwitch() {
  const language = useLanguage();
  const t = useText();
  return (
    <button type="button" className="language" onClick={() => setLanguage(language === "en" ? "hinglish" : "en")}>
      {t.otherLanguage}
    </button>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}

export function TextField(props: { label: string; value: string; onChange: (v: string) => void; maxLength?: number }) {
  return (
    <Field label={props.label}>
      <input
        type="text"
        required
        maxLength={props.maxLength ?? 255}
        autoComplete="off"
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
      />
    </Field>
  );
}

export function SearchField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const t = useText();
  return (
    <input
      type="search"
      className="search"
      aria-label={t.work.search}
      placeholder={t.work.search}
      autoComplete="off"
      enterKeyHint="search"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => {
        // Enter closes the keyboard; it must not save the form
        if (e.key !== "Enter") return;
        e.preventDefault();
        e.currentTarget.blur();
      }}
    />
  );
}

export function LoginNameField(props: {
  label?: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete?: string;
}) {
  const t = useText();
  return (
    <Field label={props.label ?? t.account.loginName}>
      <input
        type="text"
        required
        autoComplete={props.autoComplete ?? "username"}
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
      />
    </Field>
  );
}

export function PasswordField(props: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete: "current-password" | "new-password";
  /** Opens the number keypad, for a PIN. */
  keypad?: boolean;
  optional?: boolean;
}) {
  const [shown, setShown] = useState(false);
  const t = useText();
  return (
    <div className="password">
      <Field label={props.label}>
        <input
          type={shown ? "text" : "password"}
          inputMode={props.keypad ? "numeric" : undefined}
          required={!props.optional}
          autoComplete={props.autoComplete}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          value={props.value}
          onChange={(e) => props.onChange(e.target.value)}
        />
      </Field>
      <button
        type="button"
        className="eye"
        aria-label={shown ? t.account.hide : t.account.show}
        title={shown ? t.account.hide : t.account.show}
        onClick={() => setShown(!shown)}
      >
        <EyeIcon crossed={shown} />
      </button>
    </div>
  );
}

export function DateField(props: { label: string; value: string; max?: string; onChange: (v: string) => void }) {
  return (
    <Field label={props.label}>
      <input type="date" required value={props.value} max={props.max} onChange={(e) => props.onChange(e.target.value)} />
    </Field>
  );
}

/** A value that is no longer offered shows as not chosen, and the form then asks for a choice. */
export function Picker(props: {
  label: string;
  value: string;
  onChange: (id: string) => void;
  options: { id: string; name: string }[];
}) {
  const t = useText();
  const offered = props.options.some((o) => o.id === props.value);
  return (
    <Field label={props.label}>
      <select required value={offered ? props.value : ""} onChange={(e) => props.onChange(e.target.value)}>
        <option value="" disabled>
          {t.choose}
        </option>
        {props.options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </select>
    </Field>
  );
}

export function SizePicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const { products } = useMasters();
  const t = useText();
  const offered = products.some((p) => p.is_active && p.sizes.some((s) => s.is_active && s.id === value));
  return (
    <Field label={t.productAndSize}>
      <select required value={offered ? value : ""} onChange={(e) => onChange(e.target.value)}>
        <option value="" disabled>
          {t.choose}
        </option>
        {products
          .filter((p) => p.is_active)
          .map((p) => (
            <optgroup key={p.id} label={p.name}>
              {p.sizes
                .filter((s) => s.is_active)
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {t.sizeOf(p.name, s.size_name)}
                  </option>
                ))}
            </optgroup>
          ))}
      </select>
    </Field>
  );
}

/** One ruled line of the register: a name on the left, a number written on the right. */
export function QuantityLine(props: {
  label: string;
  note?: ReactNode;
  unit?: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <label className="line">
      <span className="line-name">
        {props.label}
        {props.note && <small>{props.note}</small>}
      </span>
      <input
        className="quantity"
        inputMode="decimal"
        autoComplete="off"
        placeholder="0"
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
      />
      {props.unit && <span className="unit">{props.unit.toLowerCase()}</span>}
    </label>
  );
}

export function Line({ label, note, children }: { label: ReactNode; note?: ReactNode; children?: ReactNode }) {
  return (
    <div className="line">
      <span className="line-name">
        {label}
        {note && <small>{note}</small>}
      </span>
      {children}
    </div>
  );
}

export function Choice<T extends string>(props: { options: [T, string][]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="choice">
      {props.options.map(([id, label]) => (
        <button key={id} type="button" aria-pressed={id === props.value} onClick={() => props.onChange(id)}>
          {label}
        </button>
      ))}
    </div>
  );
}

type Save = ReturnType<typeof useSave>;

export function Notice({ notice }: { notice: Save["notice"] }) {
  return (
    <div aria-live="polite">{notice && <p className={`notice ${notice.kind}`}>{notice.text}</p>}</div>
  );
}

/** Opens the guide beside the app, so nothing typed is lost. */
export function GuideLink({ to }: { to: Guide }) {
  const language = useLanguage();
  const t = useText();
  return (
    <a className="guide" href={guideUrl(to, language)} target="_blank" rel="noreferrer">
      {t.guide.link}
    </a>
  );
}

/** The app's video, to watch here or keep. */
export function Video({ pages = false }: { pages?: boolean }) {
  const t = useText();
  const video = pages ? PAGES_VIDEO : VIDEO;
  const words = pages ? t.guide.pages : t.guide;
  return (
    <>
      <p className="hint">{words.videoHint}</p>
      <video controls playsInline preload="none" poster={video.poster} src={video.url} aria-label={words.video} />
      <a className="primary button navy" href={video.url} download={video.fileName}>
        {words.download}
      </a>
    </>
  );
}

export function PageTitle({ guide, children }: { guide: Guide; children: ReactNode }) {
  return (
    <div className="title">
      <h1>{children}</h1>
      <GuideLink to={guide} />
    </div>
  );
}

/** A tab's name, and in one line what it is for. */
export function TabTitle({ tab }: { tab: Tab }) {
  const t = useText();
  return (
    <div>
      <PageTitle guide={tab}>{t[tab].title}</PageTitle>
      <p className="hint">{t[tab].about}</p>
    </div>
  );
}

/** The way to each worker's day, from the pages where it is written down. */
export function ReportLink() {
  const t = useText();
  return (
    <div className="ruled">
      <a className="line" href="#/report">
        <span className="line-name">
          {t.report.title}
          <small>{t.report.about}</small>
        </span>
        <ArrowIcon to="right" />
      </a>
    </div>
  );
}

/** Large enough to notice in a busy factory. Closes on a tap, or by itself. */
export function SavedPanel({ message, onClose }: { message: string | null; onClose: () => void }) {
  const t = useText();
  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(onClose, 8000);
    return () => clearTimeout(timer);
  }, [message, onClose]);
  return (
    <div role="status" className="saved">
      {message && (
        <button type="button" title={t.close} onClick={onClose}>
          <Tick />
          <span>{message}</span>
        </button>
      )}
    </div>
  );
}

export function SaveForm(props: { saving: Save; button: string; onSave: () => Promise<string | null>; children: ReactNode }) {
  const t = useText();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void props.saving.save(props.onSave);
  };
  return (
    <form onSubmit={submit}>
      {props.children}
      <Notice notice={props.saving.notice} />
      <button className="primary" disabled={props.saving.busy}>
        {props.saving.busy ? t.saving : props.button}
      </button>
    </form>
  );
}

/** Shows loading, failure and emptiness the same way everywhere. */
export function Loaded<T>(props: {
  from: { data?: T[]; error?: string; reload: () => void };
  empty: string;
  children: (rows: T[]) => ReactNode;
}) {
  const { data, error, reload } = props.from;
  const t = useText();
  const content = () => {
    if (!data) return error ? null : <p className="quiet">{t.loading}</p>;
    return data.length === 0 ? <p className="quiet">{props.empty}</p> : props.children(data);
  };
  return (
    <>
      {error && (
        <div className="notice error">
          {error}{" "}
          <button type="button" className="link" onClick={reload}>
            {t.tryAgain}
          </button>
        </div>
      )}
      {content()}
    </>
  );
}
