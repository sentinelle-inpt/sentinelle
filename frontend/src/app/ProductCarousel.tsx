import { useRef, useState } from 'react'
import Jewel from '../components/Jewel'
import PriceHistory, { type ProductSample } from './PriceHistory'

const products: ProductSample[] = [
  {
    name: 'Galaxy S26',
    seller: 'AtlasMobile',
    art: 'art0',
    prices: [9299, 9199, 8999, 8999, 8499],
  },
  {
    name: 'Ordinateur portable · 16 Go',
    seller: 'NovaTech',
    art: 'art4',
    prices: [9950, 9790, 9790, 9590, 9500],
  },
  {
    name: 'Sérum visage · 30 ml',
    seller: 'Maison Soin',
    art: 'art5',
    prices: [289, 289, 259, 249, 269],
  },
]

const wrap = (index: number) => (index + products.length) % products.length

export default function ProductCarousel() {
  const [selected, select] = useState(0)
  const [open, setOpen] = useState(false)
  const [travel, setTravel] = useState(0)
  const drag = useRef<{
    pointer: number
    start: number
    caseIndex?: number
  } | null>(null)
  const suppressClick = useRef(false)
  const toggle = useRef<HTMLButtonElement>(null)
  const product = products[selected]

  function go(index: number) {
    select(wrap(index))
    setOpen(false)
  }

  function activate(index: number) {
    if (index === selected) setOpen(true)
    else go(index)
    toggle.current?.focus()
  }

  return (
    // Arrow keys bubble up from the buttons inside; the section itself is not a control.
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <section
      className="sample"
      aria-label="Exemples de suivi des prix"
      data-open={open}
      onKeyDown={(event) => {
        if (open || event.altKey || event.ctrlKey || event.metaKey) return
        if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
        event.preventDefault()
        go(selected + (event.key === 'ArrowRight' ? 1 : -1))
        toggle.current?.focus()
      }}
    >
      <div className="sampleFaces" id="hero-sample">
        <div
          className="sampleCover"
          inert={open}
          data-dragging={travel !== 0}
          onPointerDown={(event) => {
            if (!event.isPrimary || event.button !== 0) return
            suppressClick.current = false
            const target =
              event.target instanceof Element
                ? event.target.closest<HTMLButtonElement>('[data-case-index]')
                : null
            drag.current = {
              pointer: event.pointerId,
              start: event.clientX,
              caseIndex: target ? Number(target.dataset.caseIndex) : undefined,
            }
          }}
          onPointerLeave={(event) => {
            if (!event.currentTarget.hasPointerCapture(event.pointerId))
              drag.current = null
          }}
          onPointerMove={(event) => {
            const gesture = drag.current
            if (gesture?.pointer !== event.pointerId) return
            const distance = event.clientX - gesture.start
            if (!suppressClick.current && Math.abs(distance) < 9) return
            if (!suppressClick.current)
              event.currentTarget.setPointerCapture(event.pointerId)
            suppressClick.current = true
            setTravel(Math.max(-95, Math.min(95, distance * 0.7)))
          }}
          onPointerUp={(event) => {
            const gesture = drag.current
            if (gesture?.pointer !== event.pointerId) return
            const distance = event.clientX - gesture.start
            drag.current = null
            setTravel(0)
            if (Math.abs(distance) >= 34) go(selected + (distance < 0 ? 1 : -1))
            else if (
              event.pointerType === 'touch' &&
              !suppressClick.current &&
              gesture.caseIndex !== undefined
            ) {
              suppressClick.current = true
              activate(gesture.caseIndex)
            }
          }}
          onLostPointerCapture={(event) => {
            if (event.target !== event.currentTarget) return
            drag.current = null
            setTravel(0)
          }}
          onPointerCancel={() => {
            drag.current = null
            setTravel(0)
          }}
        >
          <div className="sampleRack" style={{ translate: travel + 'px' }}>
            {products.map((item, index) => {
              const slot = wrap(index - selected)
              return (
                <button
                  key={item.name}
                  className="sampleCase"
                  data-case-index={index}
                  data-position={
                    slot === 0 ? 'center' : slot === 1 ? 'right' : 'left'
                  }
                  type="button"
                  aria-label={
                    (slot === 0 ? 'Ouvrir le relevé ' : 'Sélectionner ') +
                    item.name
                  }
                  onClick={(event) => {
                    if (event.detail > 0 && suppressClick.current) return
                    activate(index)
                  }}
                >
                  <Jewel art={item.art} no={index + 1} />
                </button>
              )
            })}
          </div>
        </div>
        <div className="sampleChart" inert={!open}>
          <PriceHistory key={product.name} product={product} />
        </div>
      </div>
      <div className="sampleCaption">
        <div className="sampleNavigation">
          <button
            type="button"
            aria-label="Produit précédent"
            onClick={() => go(selected - 1)}
          >
            ←
          </button>
          <button
            type="button"
            aria-label="Produit suivant"
            onClick={() => go(selected + 1)}
          >
            →
          </button>
        </div>
        <span aria-live="polite">
          {product.name}
          <small>
            Exemple fictif · {selected + 1}/{products.length}
          </small>
        </span>
        <button
          type="button"
          ref={toggle}
          aria-expanded={open}
          aria-controls="hero-sample"
          onClick={() => setOpen(!open)}
        >
          {open ? 'Refermer le relevé ↖' : 'Ouvrir le relevé ↗'}
        </button>
      </div>
    </section>
  )
}
