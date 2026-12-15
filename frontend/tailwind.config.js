/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#f7f8fc',
        ink: '#19192e',
        line: '#e4e5ee',
        brand: {
          DEFAULT: '#6842df',
          dark: '#5031b3',
          light: '#ede8ff',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
