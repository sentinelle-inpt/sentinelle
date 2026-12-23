import { useState } from 'react'

export type ProductSample = {
  name: string
  seller: string
  art: string
  prices: number[]
}

const days = [2, 5, 8, 11, 14]
const format = new Intl.NumberFormat('fr-FR')

export default function PriceHistory({ product }: { product: ProductSample }) {
  const readings = product.prices.map((price, i) => ({ day: days[i], price }))
  const top = Math.floor(Math.max(...product.prices) / 100 + 1) * 100
  const bottom = Math.ceil(Math.min(...product.prices) / 100 - 1) * 100
  const position = (index: number) => 6 + (index * 88) / (readings.length - 1)
  const height = (price: number) => ((top - price) / (top - bottom)) * 100
  const trend = readings.map(({ price }, index) => [
    position(index),
    height(price),
  ])
  const asPolygon = (points: number[][]) =>
    'polygon(' + points.map(([x, y]) => x + '% ' + y + '%').join(', ') + ')'
  const area = asPolygon([...trend, [94, 100], [6, 100]])
  const line = asPolygon([
    ...trend,
    ...trend.map(([x, y]) => [x, y + 2]).reverse(),
  ])
  const [selected, select] = useState(readings.length - 1)
  const reading = readings[selected]
  const difference = reading.price - readings[0].price

  return (
    <figure className="priceHistory" aria-labelledby="price-title">
      <figcaption>
        <small>Suivi des prix · Exemple fictif</small>
        <h2 id="price-title">
          {product.name} · {product.seller}
        </h2>
      </figcaption>
      <div className="priceReading" aria-live="polite">
        <strong>{format.format(reading.price)} MAD</strong>
        <span>
          {reading.day} déc. ·{' '}
          {selected === 0
            ? 'Prix de départ'
            : (difference > 0 ? '+' : difference < 0 ? '−' : '') +
              format.format(Math.abs(difference)) +
              ' MAD depuis le 2 déc.'}
        </span>
      </div>
      <div className="priceGrid">
        <div className="priceAxis" aria-hidden="true">
          {[top, (top + bottom) / 2, bottom].map((value) => (
            <span key={value}>{format.format(value)}</span>
          ))}
        </div>
        <div
          className="pricePlot"
          role="group"
          aria-label="Relevés de prix en dirhams"
        >
          <div className="priceTrace" aria-hidden="true">
            <div className="priceArea" style={{ clipPath: area }} />
            <div className="priceLine" style={{ clipPath: line }} />
          </div>
          {readings.map(({ day, price }, index) => (
            <button
              key={day}
              type="button"
              className="pricePoint"
              style={{ left: position(index) + '%', top: height(price) + '%' }}
              aria-label={day + ' décembre, ' + format.format(price) + ' MAD'}
              aria-pressed={selected === index}
              onClick={() => select(index)}
            />
          ))}
        </div>
        <div className="priceDates" aria-hidden="true">
          <span>02 DÉC.</span>
          <span>14 DÉC.</span>
        </div>
      </div>
    </figure>
  )
}
