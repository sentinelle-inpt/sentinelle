import { useState } from 'react'
import { Link } from 'react-router-dom'
import ProductCarousel from './ProductCarousel'
import Wordmark from './Wordmark'
import { token } from '../api/client'
import './archive.css'
import './landing.css'

const examples = [
  [
    'Galaxy S26 · 256 Go',
    '8 499 MAD',
    'AtlasMobile propose le meilleur prix parmi trois vendeurs.',
    'art0',
  ],
  [
    'Ordinateur portable · 16 Go',
    '− 450 MAD',
    'Le prix est passé de 9 950 à 9 500 MAD depuis le dernier relevé.',
    'art4',
  ],
  [
    'Fibre · 200 Mb/s',
    '2 offres sur 5',
    'Deux opérateurs offrent les frais d’installation cette semaine.',
    'art2',
  ],
]
const steps = [
  [
    'Configurer',
    'Définissez un objectif, des modules et des sources web, API ou RSS.',
  ],
  ['Collecter', 'Archivez les pages et les captures des sources autorisées.'],
  [
    'Nettoyer',
    'Normalisez les prix, rapprochez les modèles et retirez les doublons.',
  ],
  [
    'Analyser',
    'Comparez les offres et repérez les changements entre deux relevés.',
  ],
  [
    'Restituer',
    'Explorez les tableaux de bord et exportez vos rapports PDF, HTML ou CSV.',
  ],
]
const modules = [
  [
    'Comparaison concurrentielle',
    'Comparez prix et disponibilité pour un même produit.',
  ],
  [
    'Suivi des prix',
    'Repérez les hausses et les baisses depuis le dernier relevé.',
  ],
  [
    'Matrice SWOT',
    'Reliez forces, faiblesses, opportunités et menaces aux observations.',
  ],
  [
    'Tendances et actualités',
    'Suivez les mots-clés et la part de voix dans les flux RSS.',
  ],
]
function cards(items: string[][]) {
  return (
    <div className="landGrid">
      {items.map(([name, info], i) => (
        <article key={name}>
          <small>0{i + 1}</small>
          <h3>{name}</h3>
          <p>{info}</p>
        </article>
      ))}
    </div>
  )
}
function jump(id: string) {
  document.getElementById(id)?.scrollIntoView({
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches
      ? 'instant'
      : 'smooth',
  })
}
export default function Landing() {
  const [index, setIndex] = useState(0)
  const [product, value, note, art] = examples[index]
  const signed = !!token.get()
  const start = (
    <Link className="enter" to={signed ? '/projects' : '/login'}>
      {signed ? 'Accéder aux projets' : 'Se connecter'} ↗
    </Link>
  )
  return (
    <main className="landing" lang="fr" dir="ltr">
      <section className="opening" id="top">
        <div className="mast">
          <Wordmark />
          <div className="chapters">
            <button onClick={() => jump('showcase')}>Exemples</button>
            <button onClick={() => jump('how-it-works')}>Méthode</button>
            <button onClick={() => jump('modules')}>Analyses</button>
          </div>
          {start}
        </div>
        <div className="heroContent">
          <div className="introFoot">
            <div>
              <h1>
                Suivez les prix
                <br />
                de vos concurrents.
              </h1>
            </div>
            <p>
              <span>( Veille concurrentielle )</span>Comparez les prix, suivez
              les offres et retrouvez la source de chaque chiffre.
            </p>
            <button onClick={() => jump('purpose')}>
              Découvrir la méthode ↓
            </button>
          </div>
          <ProductCarousel />
        </div>
      </section>
      <div className="folio">
        <section id="showcase">
          <div key={art} className={'illustration ' + art} />
          <div aria-live="polite">
            <small>EXEMPLE FICTIF · 0{index + 1} / 03</small>
            <h3>{product}</h3>
            <strong>{value}</strong>
            <p>{note}</p>
          </div>
          <div className="row">
            <button
              aria-label="Exemple précédent"
              onClick={() => setIndex((index + 2) % 3)}
            >
              ←
            </button>
            <button
              aria-label="Exemple suivant"
              onClick={() => setIndex((index + 1) % 3)}
            >
              →
            </button>
          </div>
        </section>
        <section id="purpose">
          <h2>Pourquoi Sentinelle ?</h2>
          {cards([
            [
              'Configuration versionnée',
              'Conservez les objectifs, les sources et l’historique de vos analyses.',
            ],
            [
              'Preuves consultables',
              'Remontez du constat à la donnée nettoyée et à sa page d’origine.',
            ],
            [
              'Collecte responsable',
              'Contrôle des URL, respect de robots.txt et limitation du débit.',
            ],
          ])}
        </section>
        <section id="how-it-works">
          <h2>La méthode en 5 étapes.</h2>
          {cards(steps)}
        </section>
        <section id="modules">
          <h2>Les analyses.</h2>
          {cards(modules)}
        </section>
        <section>
          <h2>Prêt à lancer votre première veille ?</h2>
          <div className="row">
            {start}
            {!signed && (
              <Link className="textLink" to="/register">
                Créer un compte
              </Link>
            )}
          </div>
        </section>
        <footer>
          Sentinelle · INPT{' '}
          <button onClick={() => jump('top')}>Retour en haut ↑</button>
        </footer>
      </div>
    </main>
  )
}
