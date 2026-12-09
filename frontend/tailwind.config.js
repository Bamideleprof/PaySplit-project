/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#2fa4f5", dark: "#1b87d6", soft: "#eaf5fe", mist: "#f4f9fd" },
        ink: { DEFAULT: "#0b1b2b", soft: "#4a5b6c", faint: "#8896a5" },
      },
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"], display: ["DM Sans", "Inter", "system-ui", "sans-serif"] },
      boxShadow: { card: "0 1px 2px rgba(11,27,43,.04), 0 8px 24px rgba(11,27,43,.05)" },
    },
  },
  plugins: [],
};
