/**
 * postcss.config.js - PostCSS Configuration
 *
 * Chains the Tailwind CSS plugin with autoprefixer so Tailwind's
 * generated CSS is automatically vendor-prefixed for browser support.
 */

module.exports = {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
