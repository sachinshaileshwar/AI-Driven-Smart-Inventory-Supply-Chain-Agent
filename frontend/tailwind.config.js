/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#F5F6F8',
        surface: '#FFFFFF',
        ink: '#18212F',
        muted: '#697586',
        brand: {
          DEFAULT: '#5746D8',
          hover: '#4736C4',
          soft: '#F3F1FD',
        },
        teal: '#16A085',
        border: '#E5E8EF',
        status: {
          critical: '#DC4C4C',
          warning: '#E5A13B',
          success: '#199B70',
          info: '#4384D8',
          neutral: '#7C8797',
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(24, 33, 47, 0.04)',
        'card-hover': '0 8px 22px -6px rgba(24, 33, 47, 0.10)',
      },
    },
  },
  plugins: [],
};
