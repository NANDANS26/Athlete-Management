export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: '#646cff',
        secondary: '#535bf2',
        accent: '#06b6d4',
        dark: '#090d16',
        surface: '#111827',
        'surface-elevated': '#172033',
      },
      boxShadow: {
        'glow-primary': '0 0 24px -4px rgba(100, 108, 255, 0.35)',
        'card-dark': '0 8px 30px rgba(0, 0, 0, 0.45)',
      },
      animation: {
        'pulse-glow': 'pulse-glow 2.5s infinite',
        'float': 'float 6s ease-in-out infinite',
      },
      keyframes: {
        'pulse-glow': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(100, 108, 255, 0.4)' },
          '50%': { boxShadow: '0 0 24px 6px rgba(100, 108, 255, 0.22)' },
        },
        'float': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-14px)' },
        },
      },
    },
  },
  plugins: [],
};
