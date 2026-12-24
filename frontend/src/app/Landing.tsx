// Public page: what Sentinelle does, with one invented example per sector.
import { useState } from "react";
import { AppWindow, Briefcase, Landmark, Plane, ShoppingCart, Wifi } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { buttonStyles, fmtNum, Table } from "../components/ui";
import { currentLanguage } from "../i18n";
import { cn } from "../lib/cn";
import { LanguageMenu, ThemeMenu } from "./Shell";
import Wordmark from "./Wordmark";

type Example = { key: string; icon: typeof Wifi; money: boolean; rows: [company: string, before: number, now: number][] };
const EXAMPLES: Example[] = [
  { key: "retail", icon: ShoppingCart, money: true, rows: [["A", 949, 899], ["B", 949, 949], ["C", 929, 929]] },
  { key: "banking", icon: Landmark, money: true, rows: [["A", 5, 6], ["B", 4, 4], ["C", 4.5, 4.5]] },
  { key: "telecom", icon: Wifi, money: true, rows: [["A", 35, 35], ["B", 36, 32], ["C", 39, 39]] },
  { key: "software", icon: AppWindow, money: true, rows: [["A", 12, 12], ["B", 10, 10], ["C", 12, 15]] },
  { key: "travel", icon: Plane, money: true, rows: [["A", 110, 110], ["B", 98, 98], ["C", 140, 120]] },
  { key: "jobs", icon: Briefcase, money: false, rows: [["A", 30, 42], ["B", 18, 18], ["C", 27, 25]] },
];
const STEPS = ["choose", "collect", "analyse", "share"] as const;
const ANALYSES = ["comparison", "changes", "swot", "trends"] as const;
const TRUST = ["proof", "responsible", "history"] as const;

export default function Landing() {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState(EXAMPLES[0]);
  const euros = new Intl.NumberFormat(currentLanguage().locale, { style: "currency", currency: "EUR", minimumFractionDigits: 0 });
  const show = (n: number) => (chosen.money ? euros.format(n) : fmtNum(n));
  return (
    <div className="min-h-screen">
      <header className="border-b">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-2 px-4 lg:px-8">
          <Wordmark />
          <div className="ms-auto flex items-center gap-1">
            <LanguageMenu /><ThemeMenu />
            <Link to="/login" className={buttonStyles({ variant: "secondary", className: "ms-2" })}>{t("login.submit")}</Link>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl space-y-20 px-4 py-12 lg:px-8 lg:py-20">
        <section className="grid items-center gap-10 lg:grid-cols-2 lg:gap-16">
          <div>
            <h1 className="text-balance text-4xl font-semibold tracking-tight rtl:tracking-normal lg:text-5xl">{t("landing.title")}</h1>
            <p className="mt-5 max-w-prose text-lg text-muted-foreground">{t("landing.intro")}</p>
            <Link to="/register" className={buttonStyles({ className: "mt-8" })}>{t("login.create")}</Link>
          </div>
          <div className="min-w-0 rounded-xl border bg-card p-5 shadow-xs">
            <div role="group" aria-label={t("landing.sector")} className="flex flex-wrap gap-2">
              {EXAMPLES.map((e) => (
                <button key={e.key} type="button" aria-pressed={e === chosen} onClick={() => setChosen(e)}
                  className={cn("inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm [&_svg]:size-4",
                    e === chosen ? "border-primary bg-accent font-medium text-accent-foreground" : "text-muted-foreground hover:bg-muted")}>
                  <e.icon aria-hidden />{t(`landing.sectors.${e.key}.name`)}
                </button>
              ))}
            </div>
            <div aria-live="polite" className="mt-5">
              <h2 className="mb-3 font-semibold">{t(`landing.sectors.${chosen.key}.item`)}</h2>
              <Table head={[t("landing.company"), t("landing.before"), t("landing.now")]}>
                {chosen.rows.map(([company, before, now]) => (
                  <tr key={company}>
                    <td className="px-3 py-2">{t("landing.companyName", { letter: company })}</td>
                    <td className="px-3 py-2 tabular-nums text-muted-foreground">{show(before)}</td>
                    <td className={cn("px-3 py-2 tabular-nums", now !== before && "font-semibold")}>{show(now)}</td>
                  </tr>
                ))}
              </Table>
              <p className="mt-3 text-sm">{t(`landing.sectors.${chosen.key}.finding`)}</p>
            </div>
            <p className="mt-3 text-xs text-muted-foreground">{t("landing.invented")}</p>
          </div>
        </section>
        <section>
          <h2 className="text-2xl font-semibold">{t("landing.how")}</h2>
          <ol className="mt-6 grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((s, i) => (
              <li key={s} className="border-t-2 border-primary pt-4">
                <h3 className="font-semibold">{i + 1}. {t(`landing.steps.${s}.title`)}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{t(`landing.steps.${s}.text`)}</p>
              </li>
            ))}
          </ol>
        </section>
        <section className="grid gap-12 lg:grid-cols-2 lg:gap-16">
          {([["analyses", ANALYSES], ["trust", TRUST]] as const).map(([group, items]) => (
            <div key={group}>
              <h2 className="text-2xl font-semibold">{t(`landing.${group}.title`)}</h2>
              <dl className="mt-4 divide-y">
                {items.map((k) => (
                  <div key={k} className="py-4">
                    <dt className="font-medium">{t(`landing.${group}.${k}.title`)}</dt>
                    <dd className="mt-1 text-sm text-muted-foreground">{t(`landing.${group}.${k}.text`)}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </section>
      </main>
      <footer className="border-t py-6 text-center text-sm text-muted-foreground">Sentinelle · INPT</footer>
    </div>
  );
}
