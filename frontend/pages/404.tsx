/**
 * 404.tsx - Custom Not Found Page
 *
 * Rendered whenever a user visits a route that does not exist.
 * Shows a friendly message and a link back to the dashboard.
 */

import Link from 'next/link'

export default function Custom404() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-6xl font-bold text-gray-900">404</h1>
        <p className="mt-4 text-xl text-gray-600">Page not found</p>
        {/* Primary action - navigate back to the dashboard */}
        <Link href="/" className="mt-6 inline-block btn btn-primary">
          Go to Dashboard
        </Link>
      </div>
    </div>
  )
}
