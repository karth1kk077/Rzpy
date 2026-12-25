/**
 * _app.tsx - Custom Next.js App Component
 *
 * Root layout wrapper applied to every page in the application.
 * Provides the shared navigation bar and consistent page structure
 * for the Razorpay Payment Recovery Agent dashboard.
 */

import '../styles/globals.css'
import type { AppProps } from 'next/app'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import axios from 'axios'
import { api, getSession } from '../lib/api'
import type { Role } from '../lib/api'

export default function App({ Component, pageProps }: AppProps) {
  const [role, setRole] = useState<Role | null>(null)
  const [token, setToken] = useState('')
  const [signingIn, setSigningIn] = useState(false)
  const [notice, setNotice] = useState('')

  function signOut() {
    delete api.defaults.headers.common.Authorization
    setRole(null)
  }

  useEffect(() => {
    const interceptor = api.interceptors.response.use(undefined, (error) => {
      const activeAuthorization = api.defaults.headers.common.Authorization
      if (
        error.response?.status === 401 &&
        activeAuthorization &&
        error.config?.headers?.Authorization === activeAuthorization
      ) {
        signOut()
        setNotice('Your access token was rejected. Sign in again.')
      }
      return Promise.reject(error)
    })
    return () => api.interceptors.response.eject(interceptor)
  }, [])

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const accessToken = token.trim()
    if (!accessToken) return

    setNotice('')
    setSigningIn(true)
    try {
      const { data } = await getSession(accessToken)
      api.defaults.headers.common.Authorization = `Bearer ${accessToken}`
      setToken('')
      setRole(data.role)
    } catch (error) {
      setNotice(axios.isAxiosError(error) && error.response?.status === 401
        ? 'The API access token was rejected.'
        : 'Could not connect to the API. Try again.')
    } finally {
      setSigningIn(false)
    }
  }

  if (!role) {
    return (
      <main className="mx-auto max-w-md px-4 py-16">
        <form className="card space-y-4" onSubmit={signIn}>
          <h1 className="text-2xl font-bold text-gray-900">Payment Recovery Agent</h1>
          <label className="block text-sm font-medium text-gray-700" htmlFor="access-token">
            API access token
          </label>
          <input
            id="access-token"
            className="w-full rounded-md border border-gray-300 px-3 py-2"
            type="password"
            autoComplete="off"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            required
          />
          {notice && <p className="text-sm text-red-700" role="alert">{notice}</p>}
          <button className="btn btn-primary" type="submit" disabled={signingIn}>
            {signingIn ? 'Signing in...' : 'Sign in'}
          </button>
        </form>
      </main>
    )
  }

  return (
    <div className="min-h-screen">
      {/* Top navigation bar with app branding and navigation links */}
      <nav className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16 items-center">
            {/* Left side: App title and main navigation links */}
            <div className="flex items-center space-x-8">
              <Link href="/" className="text-xl font-bold text-primary">
                Payment Recovery Agent
              </Link>
              {/* Desktop navigation - hidden on small screens */}
              <div className="hidden md:flex space-x-4">
                <Link href="/" className="text-gray-700 hover:text-primary px-3 py-2 rounded-md text-sm font-medium">
                  Dashboard
                </Link>
                <Link href="/feed" className="text-gray-700 hover:text-primary px-3 py-2 rounded-md text-sm font-medium">
                  Live Feed
                </Link>
              </div>
            </div>
            <div className="flex items-center space-x-2">
              <span className="text-xs text-gray-500">Razorpay AI Buildathon 2026</span>
              <button className="btn btn-secondary" onClick={signOut}>Sign out</button>
            </div>
          </div>
        </div>
      </nav>

      {/* Main content area - renders the active page component */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Component {...pageProps} role={role} />
      </main>
    </div>
  )
}
