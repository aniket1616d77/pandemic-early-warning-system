/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 950: "#050a1c", 900: "#0a1130", 800: "#111a42", 700: "#1b2760" },
        brand: { DEFAULT: "#6366f1", dark: "#4f46e5", light: "#a5b4fc" },
        ink: "#e2e8f0",
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI Variable Text", "Segoe UI", "ui-sans-serif", "system-ui", "Roboto", "sans-serif"],
      },
      boxShadow: {
        card: "inset 0 1px 0 rgba(255,255,255,.06), 0 10px 30px -12px rgba(2,6,23,.7)",
        lift: "inset 0 1px 0 rgba(255,255,255,.09), 0 18px 40px -14px rgba(79,70,229,.45)",
      },
      keyframes: {
        "page-in": { from: { opacity: "0", transform: "translateY(10px)" }, to: { opacity: "1", transform: "none" } },
        "fade-in": { from: { opacity: "0" }, to: { opacity: "1" } },
        "fade-out": { from: { opacity: "1" }, to: { opacity: "0" } },
        "pop-in": { from: { opacity: "0", transform: "translateY(12px) scale(.96)" }, to: { opacity: "1", transform: "none" } },
        "pop-out": { from: { opacity: "1", transform: "none" }, to: { opacity: "0", transform: "translateY(8px) scale(.97)" } },
        "slide-in": { from: { transform: "translateX(-100%)" }, to: { transform: "none" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        drift: { "0%,100%": { transform: "translate3d(0,0,0) scale(1)" }, "50%": { transform: "translate3d(4%,3%,0) scale(1.08)" } },
        grow: { from: { transform: "scaleX(0)" }, to: { transform: "scaleX(1)" } },
      },
      animation: {
        // "backwards" (not "both") so no transform lingers once the page has settled
        "page-in": "page-in .35s cubic-bezier(.22,1,.36,1) backwards",
        "fade-in": "fade-in .18s ease-out backwards",
        "fade-out": "fade-out .16s ease-in forwards",
        "pop-in": "pop-in .22s cubic-bezier(.22,1,.36,1) backwards",
        "pop-out": "pop-out .16s ease-in forwards",
        "slide-in": "slide-in .25s cubic-bezier(.22,1,.36,1) backwards",
        shimmer: "shimmer 1.4s infinite",
        drift: "drift 18s ease-in-out infinite",
        grow: "grow .8s cubic-bezier(.22,1,.36,1) backwards",
      },
    },
  },
  plugins: [],
};
