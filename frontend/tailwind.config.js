/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        church: {
          navy: '#183B68',
          dark: '#112A4D',
          gold: '#F3E900',
          'gold-hover': '#DFD600',
          blue: '#315F98',
          bg: '#F3F6FB',
          text: '#172B4D',
          card: '#FFFFFF',
        }
      },
      fontFamily: {
        amharic: ['"Noto Sans Ethiopic"', 'system-ui', 'sans-serif'],
      }
    },
  },
  plugins: [],
}

