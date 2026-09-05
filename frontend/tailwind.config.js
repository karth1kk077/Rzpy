/**
 * tailwind.config.js - Tailwind CSS Configuration
 *
 * Scans the Pages Router source directories so Tailwind only generates
 * the utility classes actually used, and extends the default palette
 * with the app's brand colors.
 */

module.exports = {
  // Files scanned for class names used in the app
  content: [
    './pages/**/*.{js,ts,jsx,tsx}',
    './components/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        // Brand primary (indigo) - used for links and primary buttons
        primary: '#4F46E5',
        // Secondary accent (emerald green)
        secondary: '#10B981',
        // Danger (red) - failed states and destructive actions
        danger: '#EF4444',
        // Warning (amber) - abandoned / attention states
        warning: '#F59E0B',
      },
    },
  },
  plugins: [],
}
