# Travio Web (`web/`)

Next.js App Router frontend (JavaScript/JSX only, Tailwind CSS v4).

## Commands

```bash
npm install
npm run dev      # http://localhost:3000 (style guide at /styleguide)
npm run lint     # ESLint checks
npm run build    # Production build
```

## Design Tokens

All brand colors, light/dark semantic CSS variables, `@theme inline` Tailwind v4 mappings, typography rules, focus rings, and reduced-motion rules live in [app/globals.css](app/globals.css). Fonts (`Plus Jakarta Sans` and `Inter`) are loaded via `next/font/google` in [app/layout.jsx](app/layout.jsx).

## Components

- `components/ui/Button.jsx` — primary, secondary, ghost, danger variants; sm/md/lg sizes; loading & disabled states
- `components/ui/Input.jsx` — accessible labeled input with optional hint and error states
- `components/ui/Card.jsx` — surface container with 12px radius, border, and optional `<h3>` title
- `components/ui/Badge.jsx` — pill badge with neutral, verified, estimated, warning, and info tones
- `components/ui/Spinner.jsx` — CSS-only loading spinner with accessible status role
- `components/ui/Logo.jsx` — lowercase `travio` wordmark with inline saffron map-pin SVG dot
- `components/ThemeToggle.jsx` — client toggle for `data-theme` (`light` / `dark`)
