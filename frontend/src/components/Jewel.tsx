// A project shown as a record case (Boudli). Pure artwork: its lettering is drawn by the stylesheet,
// so that it never competes with the name of the link or button around it.
export default function Jewel({ art, no }: { art: string; no: number }) {
  return (
    <div className="jewel" aria-hidden="true">
      <div className="caseSpine"><i /><i /></div>
      <div className={`print ${art}`}>
        <div className="pressing">
          <b data-print={`SE–${String(no).padStart(2, "0")}`} />
          <span data-print="Sentinelle" />
        </div>
        <div className="imprint" data-print={`SNTL / ${String(no).padStart(3, "0")}`}><i /></div>
      </div>
      <div className="glass" />
      <i className="catch upper" />
      <i className="catch lower" />
    </div>
  );
}
