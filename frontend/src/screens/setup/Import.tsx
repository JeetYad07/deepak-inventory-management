import { useState } from "react";
import { download, upload } from "../../api";
import { useReloadMasters, useSave } from "../../hooks";
import { getLanguage, useText } from "../../language";
import { translateServerError } from "../../serverErrors";
import type { ImportNote, ImportResult } from "../../types";
import { Field, Line, Notice, SaveForm } from "../../ui";

const found = (r: ImportResult) => r.workers + r.materials + r.products + r.sizes;
export const canSave = (r: ImportResult) => r.mistakes.length === 0 && found(r) > 0;

export function Import() {
  const t = useText();
  const reloadMasters = useReloadMasters();
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);
  const template = useSave();
  const sending = useSave();

  const choose = (chosen: File | undefined) => {
    if (!chosen) return;
    setFile(chosen);
    setResult(null);
  };
  const ready = result !== null && canSave(result);
  const send = async () => {
    if (!file) throw new Error(t.import.chooseFirst);
    const answer = await upload<ImportResult>(`/setup/import?save=${ready}`, file);
    if (!answer.saved) {
      setResult(answer);
      return null;
    }
    setFile(null);
    setResult(null);
    void reloadMasters();
    return t.import.saved(answer.workers, answer.materials, answer.products, answer.sizes);
  };

  return (
    <>
      <p className="hint">{t.import.about}</p>
      <div className="panel">
        <button
          type="button"
          className="primary navy"
          disabled={template.busy}
          onClick={() =>
            void template.save(async () => {
              await download("/setup/import/template", "factory-import.xlsx");
              return null;
            })
          }
        >
          {t.import.template}
        </button>
        {template.notice && <Notice notice={template.notice} />}
      </div>
      <SaveForm saving={sending} button={ready ? t.import.save : t.import.check} onSave={send}>
        <Field label={t.import.file}>
          <input
            type="file"
            accept=".xlsx"
            disabled={sending.busy}
            // Emptied first, so that choosing the same corrected file again still counts as a change
            onClick={(e) => {
              e.currentTarget.value = "";
            }}
            onChange={(e) => choose(e.target.files?.[0])}
          />
        </Field>
        {file && <p className="hint">{t.import.chosen(file.name)}</p>}
        {result && <ImportPreview result={result} />}
      </SaveForm>
    </>
  );
}

export function ImportPreview({ result }: { result: ImportResult }) {
  const t = useText();
  const counts = [
    [t.setup.workers, result.workers],
    [t.setup.materials, result.materials],
    [t.import.products, result.products],
    [t.import.sizes, result.sizes],
  ] as const;
  return (
    <div role="status">
      {result.mistakes.length > 0 && (
        <>
          <p className="notice error">{t.import.correct}</p>
          <Notes rows={result.mistakes} />
        </>
      )}
      {result.mistakes.length === 0 && found(result) === 0 && <p className="notice ok">{t.import.nothingNew}</p>}
      {found(result) > 0 && (
        <>
          <h3 className="part">{t.import.found}</h3>
          <div className="ruled">
            {counts.map(([label, count]) => (
              <Line key={label} label={label}>
                <span className="figure">{count}</span>
              </Line>
            ))}
          </div>
        </>
      )}
      {result.skipped.length > 0 && (
        <details>
          <summary>{t.import.skipped(result.skipped.length)}</summary>
          <Notes rows={result.skipped} />
        </details>
      )}
    </div>
  );
}

function Notes({ rows }: { rows: ImportNote[] }) {
  const t = useText();
  return (
    <div className="ruled">
      {rows.map((n) => (
        <Line key={`${n.sheet}|${n.row}`} label={translateServerError(n.message, getLanguage())} note={t.import.place(n.sheet, n.row)} />
      ))}
    </div>
  );
}
