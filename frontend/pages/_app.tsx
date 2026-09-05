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

export default function App({ Component, pageProps }: AppProps) {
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
            {/* Right side: Event branding badge */}
            <div className="flex items-center space-x-2">
              <span className="text-xs text-gray-500">Razorpay AI Buildathon 2026</span>
            </div>
          </div>
        </div>
      </nav>

      {/* Main content area - renders the active page component */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Component {...pageProps} />
      </main>
    </div>
  )
}
