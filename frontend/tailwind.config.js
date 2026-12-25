import colors from 'tailwindcss/colors';

// Keep Tailwind opacity modifiers available in both themes.
const light = {}, dark = {};
function tone(name, day, night) {
  const rgb = hex => hex.slice(1).match(/../g).map(pair => parseInt(pair, 16)).join(' ');
  light['--' + name] = rgb(day);
  dark['--' + name] = rgb(night);
  return 'rgb(var(--' + name + ') / <alpha-value>)';
}
function scale(name, overrides) {
  return Object.fromEntries(Object.entries(overrides).map(([level, night]) =>
    [level, tone(name + '-' + level, colors[name][level], night)]));
}

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: tone('canvas', '#f7f8fc', '#10111a'),
        surface: tone('surface', '#ffffff', '#1b1c29'),
        desk: tone('desk', '#eeeff4', '#12131b'),
        ink: tone('ink', '#19192e', '#f5f4fc'),
        line: tone('line', '#e4e5ee', '#343548'),
        brand: {
          DEFAULT: '#6842df',
          dark: '#5031b3',
          light: tone('tint', '#ede8ff', '#342b55'),
        },
        zinc: scale('zinc', {50:'#232432',100:'#303142',200:'#393b4e',300:'#505267',400:'#989aae',
          500:'#aaaec3',600:'#c0c2d4',700:'#d1d3e2',800:'#e5e6f0',900:'#f5f4fc'}),
        violet: scale('violet', {50:'#2b2642',100:'#382e58',200:'#534579',800:'#d0bcff'}),
        red: scale('red', {50:'#3b222f',100:'#51283a',200:'#71354b',600:'#ff969f',700:'#ffadb3',800:'#ffc1c8'}),
        amber: scale('amber', {50:'#392f21',200:'#695031',800:'#ffd797',900:'#ffe2ae'}),
        teal: scale('teal', {50:'#153734',700:'#72e5d1',800:'#96efdc'}),
        blue: scale('blue', {50:'#202f4c',800:'#abcaff'}),
        emerald: scale('emerald', {50:'#17362f',200:'#2a5b4e'}),
      },
      textColor: { brand: { DEFAULT: tone('accent', '#6439d9', '#b69bff'), dark: tone('strong', '#5031b3', '#d2bcff') } },
      backgroundColor: { 'red-700': '#b91c1c', 'red-800': '#991b1b' },
      fontFamily: { sans: ['Inter', 'system-ui', 'sans-serif'] },
    },
  },
  plugins: [
    ({ addBase }) => addBase({
      ':root': { ...light, colorScheme: 'light' },
      ':root[data-theme="dark"]': { ...dark, colorScheme: 'dark' },
      '.page-strip, .docx-preview-host': { ...light, colorScheme: 'light', color: '#19192e' },
    }),
  ],
};
