export default function Jewel({ art, no }: { art: string; no: number }) {
  return (
    <div className="jewel" aria-hidden="true">
      <div className="caseSpine">
        <i />
        <i />
      </div>
      <div className={'print ' + art}>
        <div className="pressing">
          <b>SE–{String(no).padStart(2, '0')}</b>
          <span>Sentinelle</span>
        </div>
        <div className="imprint">
          <i />
          SNTL&nbsp; / &nbsp;{String(no).padStart(3, '0')}
        </div>
      </div>
      <div className="glass" />
      <i className="catch upper" />
      <i className="catch lower" />
    </div>
  )
}
