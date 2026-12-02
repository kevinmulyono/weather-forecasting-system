/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
      },
      colors: {
        // Selaras dengan library warna "Weather" di Penpot
        bg: "#0C0D0F",
        panel: "#16181B",
        card: "#1C1E22",
        ink: { DEFAULT: "#F4F4F2", muted: "#9B9DA3", dim: "#6B6E75" },
        accent: { DEFAULT: "#F28C3A", soft: "#F7A866" },
        chart: { blue: "#7FB2E5", rain: "#5AA9F0", green: "#5BC98B" },
        danger: "#EF5B5B",
      },
      borderRadius: { card: "26px" },
    },
  },
  plugins: [],
};
