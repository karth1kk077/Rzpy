/** @type {import('next').NextConfig} */

// Next.js configuration for the Payment Recovery Agent frontend.
// Enables React Strict Mode and exposes the backend API URL to the
// browser via NEXT_PUBLIC_API_URL (falling back to localhost:8000).
const nextConfig = {
  reactStrictMode: true,
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
  }
}

module.exports = nextConfig
