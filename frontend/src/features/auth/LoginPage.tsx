import Wordmark from '../../app/Wordmark'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { api, token } from '../../api/client'
import { Button, ErrorBox, Field, useAction } from '../../components/ui'

export default function LoginPage({ register }: { register: boolean }) {
  const nav = useNavigate()
  const cache = useQueryClient()
  const action = useAction()
  const offline = import.meta.env.MODE === 'rehearsal'
  return (
    <main className="auth workspace">
      <div className="authArt">
        <Link to="/" aria-label="Home">
          <Wordmark />
        </Link>
        <div className="authCover art0" aria-hidden="true" />
      </div>
      <div className="authAccess">
        <nav className="authRoutes" aria-label="Account">
          <NavLink to="/login">Log in</NavLink>
          <NavLink to="/register">Register</NavLink>
        </nav>
        <form
          className="panel stack"
          onSubmit={(event) => {
            event.preventDefault()
            const form = new FormData(event.currentTarget)
            action.run(async () => {
              if (offline) token.set('rehearsal')
              else {
                const email = String(form.get('email')).trim()
                const password = String(form.get('password'))
                if (register)
                  await api.post('/api/auth/register', {
                    email,
                    password,
                    full_name: form.get('name'),
                  })
                token.set((await api.login(email, password)).access_token)
              }
              cache.clear()
              nav('/projects', { replace: true })
            })
          }}
        >
          <h1>{register ? 'Create an account' : 'Welcome back'}</h1>
          {offline ? (
            <p>
              Explore sample projects in this browser. No credentials or network
              connection needed.
            </p>
          ) : (
            <>
              {register && (
                <Field label="Full name">
                  <input name="name" autoComplete="name" required />
                </Field>
              )}
              <Field label="Email">
                <input
                  name="email"
                  autoComplete="email"
                  type="email"
                  required
                />
              </Field>
              <Field label="Password">
                <input
                  name="password"
                  type="password"
                  autoComplete={register ? 'new-password' : 'current-password'}
                  minLength={register ? 8 : 1}
                  required
                />
              </Field>
            </>
          )}
          <ErrorBox error={action.error} />
          <Button type="submit" disabled={action.busy}>
            {offline ? 'Open demo' : register ? 'Create account' : 'Log in'}
          </Button>
        </form>
      </div>
    </main>
  )
}
