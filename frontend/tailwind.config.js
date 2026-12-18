/** AccessPath design tokens: NSU-style navy and gold, wayfinding yellow for routes. */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 50: "#eef3fb", 100: "#d9e4f5", 200: "#b3c8ea", 300: "#7fa1d6", 400: "#4c78bd", 500: "#2a5aa3", 600: "#1d4687", 700: "#16366b", 800: "#102a55", 900: "#0b1f40", 950: "#07152c" },
        gold: { 50: "#fff9e6", 100: "#fff0bf", 200: "#ffe285", 300: "#fdd04a", 400: "#f2b705", 500: "#d49c00", 600: "#a87a00" },
        ink: "#172033",
        go: "#17804a",
        stop: "#c8102e",
      },
      fontFamily: { sans: ['"Atkinson Hyperlegible"', "Verdana", "system-ui", "sans-serif"] },
      boxShadow: { card: "0 1px 2px rgba(16,42,85,.06), 0 4px 16px rgba(16,42,85,.06)" },
    },
  },
  plugins: [],
};
