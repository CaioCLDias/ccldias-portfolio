import defaultTheme from 'tailwindcss/defaultTheme'

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,ts}'],
  theme: {
    extend: {
      colors: {
        // Near-black page and raised panels, so the amber accent is the only colour that speaks.
        surface: { DEFAULT: '#0b0d10', raised: '#14181d', line: '#262c33' },
        // Amber, after the "Desbravador" scarf in the About illustration.
        accent: { DEFAULT: '#f5b83d', strong: '#ffc95c', ink: '#1a1203' },
        // Cool greys instead of Tailwind's neutral ones.
        gray: {
          50: '#f4f6f8',
          100: '#e6e8eb',
          200: '#cfd4da',
          300: '#b3bac3',
          400: '#9aa3ad',
          500: '#76808b',
          600: '#565f69',
          700: '#3a424b',
          800: '#262c33',
          900: '#14181d',
          950: '#0b0d10',
        },
      },
      fontFamily: {
        sans: ['"Space Grotesk Variable"', ...defaultTheme.fontFamily.sans],
        mono: ['"JetBrains Mono Variable"', ...defaultTheme.fontFamily.mono],
      },
    },
  },
  plugins: [],
}
