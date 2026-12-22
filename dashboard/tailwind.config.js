/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        kavach: {
          bg: '#090d16',
          panel: '#111827',
          border: '#1f2937',
          accent: '#38bdf8',
          danger: '#f43f5e',
          warn: '#f59e0b',
          safe: '#10b981',
        },
      },
    },
  },
  plugins: [],
}
