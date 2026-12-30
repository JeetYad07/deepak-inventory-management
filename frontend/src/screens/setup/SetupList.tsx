import { useState, type ReactNode } from "react";
import { api } from "../../api";
import { useReloadMasters, useSave } from "../../hooks";
import { useText } from "../../language";
import { LONG_LIST, matching } from "../../lists";
import { Notice, SearchField } from "../../ui";

const NEW = "new";

/** Everything of one kind: a form to add one, and each row opens its own form. */
export function SetupList<T extends { id: string; name: string }>(props: {
  rows: T[];
  addLabel: string;
  empty: string;
  isOff: (row: T) => boolean;
  note?: (row: T) => ReactNode;
  addForm: (close: () => void) => ReactNode;
  editForm: (row: T, close: () => void) => ReactNode;
}) {
  const t = useText();
  const [openId, setOpenId] = useState("");
  const [search, setSearch] = useState("");
  const close = () => setOpenId("");
  // An open row stays, so its form cannot disappear while typing
  const shown = matching(props.rows, search, { [openId]: "" });
  const off = shown.filter(props.isOff);

  const line = (row: T) => (
    <section key={row.id}>
      <button
        type="button"
        className="line opener"
        aria-expanded={openId === row.id}
        onClick={() => setOpenId(openId === row.id ? "" : row.id)}
      >
        <span className="line-name">
          {row.name}
          {props.note && <small>{props.note(row)}</small>}
        </span>
        <span aria-hidden="true">{openId === row.id ? "−" : "+"}</span>
      </button>
      {openId === row.id && <div className="opened">{props.editForm(row, close)}</div>}
    </section>
  );

  return (
    <>
      <div className="buttons">
        <button type="button" className="strong" aria-expanded={openId === NEW} onClick={() => setOpenId(openId === NEW ? "" : NEW)}>
          {props.addLabel}
        </button>
      </div>
      {openId === NEW && props.addForm(close)}
      {props.rows.length === 0 && <p className="quiet">{props.empty}</p>}
      {props.rows.length > LONG_LIST && <SearchField value={search} onChange={setSearch} />}
      {search && shown.length === 0 && <p className="quiet">{t.work.noMatch}</p>}
      <div className="ruled">{shown.filter((row) => !props.isOff(row)).map(line)}</div>
      {off.length > 0 && (
        <details>
          <summary>{t.setup.switchedOff(off.length)}</summary>
          <div className="ruled">{off.map(line)}</div>
        </details>
      )}
    </>
  );
}

/** After a save, both the list on screen and the lists behind every other screen are old. */
export function useRefresh(reload: () => void) {
  const reloadMasters = useReloadMasters();
  return () => {
    reload();
    void reloadMasters();
  };
}

/** One button that saves by itself, such as switching something off. */
export function ActionButton(props: { label: string; method: "PUT" | "POST"; path: string; body: object; done: string; onSaved: () => void }) {
  const { busy, notice, save } = useSave();
  const act = () =>
    save(async () => {
      await api(props.method, props.path, props.body);
      props.onSaved();
      return props.done;
    });
  return (
    <div>
      <button type="button" className="link" disabled={busy} onClick={act}>
        {props.label}
      </button>
      <Notice notice={notice} />
    </div>
  );
}

export function OnOffButton({ path, isActive, onSaved }: { path: string; isActive: boolean; onSaved: () => void }) {
  const t = useText();
  return (
    <ActionButton
      label={isActive ? t.setup.switchOff : t.setup.switchOn}
      method="PUT"
      path={path}
      body={{ is_active: !isActive }}
      done={isActive ? t.setup.isOff : t.setup.isOn}
      onSaved={onSaved}
    />
  );
}
