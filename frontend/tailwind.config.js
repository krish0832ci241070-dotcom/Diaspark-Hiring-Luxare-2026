/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        diaspark: {
          50: '#f0fdf6',
          100: '#dcfce9',
          200: '#bbf7d4',
          300: '#86efb4',
          400: '#4ade8c',
          500: '#16a34a',
          600: '#15803d',
          700: '#0f5c3a',
          800: '#0b442b',
          900: '#06311f',
          950: '#032014',
        },
        luxareGold: '#B8843F',
      },
    },
  },
  plugins: [],
};
