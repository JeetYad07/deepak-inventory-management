import { localDate } from "../../helpers";
import { useLoad } from "../../hooks";
import { ArrowIcon, WarningIcon } from "../../icons";
import { useText } from "../../language";
import { SECTIONS, type Section } from "../../pages";
import type { SetupSummary } from "../../types";
import { Loaded, PageTitle } from "../../ui";
import { Import } from "./Import";
import { Materials } from "./Materials";
import { Products } from "./Products";
import { Rates } from "./Rates";
import { Workers } from "./Workers";

const SCREENS = { workers: Workers, materials: Materials, products: Products, rates: Rates, import: Import };

export function Setup({ section }: { section?: Section }) {
  const t = useText();
  const Screen = section && section !== "corrections" && SCREENS[section];
  return (
    <>
      <a className="back" href={section ? "#/setup" : "#/account"}>
        <ArrowIcon to="left" />
        {section ? t.setup.title : t.account.title}
      </a>
      <PageTitle guide="setup">{section === "import" ? t.import.title : section && section !== "corrections" ? t.setup[section] : t.setup.title}</PageTitle>
      {Screen ? <Screen /> : <Home />}
    </>
  );
}

function Home() {
  const summary = useLoad<SetupSummary>(`/setup/summary?today=${localDate()}`);
  return (
    <Loaded from={{ ...summary, data: summary.data && [summary.data] }} empty="">
      {([data]) => <SetupHome summary={data} />}
    </Loaded>
  );
}

export function SetupHome({ summary }: { summary: SetupSummary }) {
  const t = useText();
  const count = {
    workers: summary.workers,
    materials: summary.materials,
    products: summary.products,
    rates: summary.work_types,
  };
  const noMaterials = summary.sizes_without_materials.length;
  const noRate = summary.work_types_without_rate.length;
  const missing: Partial<Record<Section, string | false>> = {
    products: noMaterials > 0 && t.setup.sizesNoMaterials(noMaterials),
    rates: noRate > 0 && t.setup.workNoRate(noRate),
  };
  return (
    <>
      <p className="hint">{t.setup.hint}</p>
      <div className="ruled">
        {SECTIONS.map((section) => (
          <a key={section} className="line" href={`#/setup/${section}`}>
            <span className="line-name">
              {t.setup[section]}
              {missing[section] && (
                <span className={section === "products" ? "tag bad" : "tag waiting"}>
                  <WarningIcon />
                  {missing[section]}
                </span>
              )}
            </span>
            <span className="figure">{count[section]}</span>
            <ArrowIcon to="right" />
          </a>
        ))}
      </div>
      <div className="ruled">
        <a className="line" href="#/setup/import">
          <span className="line-name">
            {t.import.title}
            <small>{t.import.about}</small>
          </span>
          <ArrowIcon to="right" />
        </a>
      </div>
    </>
  );
}
