# Travio Web (`web/`)

Next.js App Router frontend (JavaScript/JSX only, Tailwind CSS v4, Cache Components enabled).

## Commands

```bash
npm install
npm run dev      # http://localhost:3000 (style guide at /styleguide)
npm run test     # Vitest unit tests
npm run lint     # ESLint checks
npm run build    # Production build
```

## Design Tokens

All brand colors, light/dark semantic CSS variables, `@theme inline` Tailwind v4 mappings, typography rules, focus rings, and reduced-motion rules live in [app/globals.css](app/globals.css). Fonts (`Plus Jakarta Sans` and `Inter`) are loaded via `next/font/google` in [app/layout.jsx](app/layout.jsx).

## Authentication & Route Protection

- `lib/supabase/client.js` — browser Supabase client (`createBrowserClient`)
- `lib/supabase/server.js` — server Supabase client (`createServerClient` + `cookies()`)
- `lib/supabase/proxy.js` — `updateSession(request)` refreshing cookies and verifying claims via `getClaims()`
- `lib/auth/safeNext.js` — validates relative `?next=` redirect targets (blocks open redirects)
- `proxy.js` — Next.js 16 proxy protecting `/dashboard`, `/plan`, `/trips`, `/explore`, `/saved`, `/profile`, `/onboarding`
- Auth routes: `/login`, `/signup`, `/forgot-password`, `/auth/callback`, `/auth/reset-password`, `/auth/error`, and protected `/dashboard` and `/profile`

## API Client

- `lib/api/core.js` — shared `fetch` request wrapper (`NEXT_PUBLIC_API_URL`, `AbortController` timeouts, `X-Request-ID`, `ApiError`)
- `lib/api/errors.js` — `ApiError` and `toFriendlyMessage()`
- `lib/api/client.js` — `apiFetch` (client-side Supabase access token + single `401` refresh/retry)
- `lib/api/server.js` — `apiFetchServer` (`server-only`, checks `getClaims()` before forwarding token)
- `lib/api/profile.js` — client-side `getMe()` and `updateMe()`
- `lib/api/profile.server.js` — server-only `getMeServer()`

## Components

- `components/ui/Button.jsx` — primary, secondary, ghost, danger variants; sm/md/lg sizes; loading & disabled states
- `components/ui/Input.jsx` — accessible labeled input with optional hint and error states
- `components/ui/Card.jsx` — surface container with 12px radius, border, and optional `<h3>` title
- `components/ui/Badge.jsx` — pill badge with neutral, verified, estimated, warning, and info tones
- `components/ui/Spinner.jsx` — CSS-only loading spinner with accessible status role
- `components/ui/Logo.jsx` — lowercase `travio` wordmark with inline saffron map-pin SVG dot
- `components/ThemeToggle.jsx` — client toggle for `data-theme` (`light` / `dark`)
- `components/auth/AuthForm.jsx` — email/password login and signup form
- `components/auth/GoogleButton.jsx` — optional Google OAuth button (`NEXT_PUBLIC_ENABLE_GOOGLE=true`)
- `components/auth/LogoutButton.jsx` — signs out and returns to `/login`
