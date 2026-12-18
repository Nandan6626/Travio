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
- Auth routes: `/login`, `/signup`, `/forgot-password`, `/auth/callback`, `/auth/reset-password`, `/auth/error`, and protected routes under `app/(app)/` (`/dashboard`, `/plan`, `/trips`, `/explore`, `/saved`, `/profile`)

## Landing Page

The public landing page lives at `app/page.jsx` (kept static under Cache Components) and is composed from `components/landing/`:
- `SiteHeader.jsx` & `SiteFooter.jsx` — public navigation header and footer
- `Hero.jsx` & `PromptBox.jsx` — hero banner with auto-growing prompt textarea and quick example chips routing to `/plan?q=...`
- `TripIdeas.jsx`, `TripIdeaCard.jsx`, & `DestinationArt.jsx` — 6 curated Indian trip cards with original theme-aware SVG art
- `HowItWorks.jsx`, `Features.jsx`, & `CtaBand.jsx` — 3-step guide, feature grid, and final signup band
- SEO metadata & routes: `app/layout.jsx` (`metadataBase`, Open Graph, Twitter), `app/opengraph-image.jsx`, `app/robots.js`, and `app/sitemap.js`

**How to add a trip idea**:
1. Add a new object `{ slug, title, place, days, tag, blurb, prompt, art }` to `TRIP_IDEAS` in `web/lib/landing.js` (keeping `prompt` <= 500 characters and `art` matching a key in `ART_TYPES`).
2. Optionally add a new decorative SVG scene to `web/components/landing/DestinationArt.jsx` and include its key in `ART_TYPES`.

## App Shell

Every route inside `web/app/(app)/` is wrapped by `AppShell` (`web/app/(app)/layout.jsx`):
- `lib/nav.js` — `NAV_ITEMS` navigation config, `isActive()`, and `getInitials()`
- `components/icons/Icons.jsx` — inline SVG icons (`Home`, `Sparkle`, `Suitcase`, `Compass`, `Heart`, `User`, `LogOut`, `Menu`, `ChevronDown`)
- `components/shell/AppShell.jsx` — skip link, responsive sidebar/content grid, and mobile bottom bar
- `components/shell/Sidebar.jsx` — sticky `240px` sidebar (`lg+`) and `72px` icon rail (`md`–`lg`)
- `components/shell/BottomNav.jsx` — fixed 5-item bottom bar on phones (`< md`)
- `components/shell/NavLink.jsx` + `ActiveMarker.jsx` — `ActiveMarker` calls `usePathname()` inside its own small `<Suspense>` so links always render immediately
- `components/shell/TopBar.jsx` + `UserMenu.jsx` + `UserMenuButton.jsx` — top bar with `New plan`, `ThemeToggle`, and `UserMenu` wrapped in `<Suspense fallback={<AvatarSkeleton />}>`
- `components/shell/ComingSoon.jsx` — placeholder card used by `/plan`, `/trips`, `/explore`, and `/saved`

**How to add a new nav item**:
1. Add an entry `{ href, label, shortLabel?, icon, mobile }` to `NAV_ITEMS` in `web/lib/nav.js` (keeping at most 5 items with `mobile: true`).
2. If it needs a new icon, export the inline SVG in `web/components/icons/Icons.jsx` and add it to `ICON_MAP`.
3. Create `web/app/(app)/<route>/page.jsx` and ensure the route prefix is protected in `web/proxy.js`.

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

## Explore

The `/explore` page (`app/(app)/explore/page.jsx`) connects to FastAPI's `/api/v1/places/*` endpoints via `lib/api/places.js` (`searchPlaces`, `getPlace`) and `lib/explore.js`:
- `components/explore/ExploreClient.jsx` — URL-synced city + category state (`?city=...&category=...`), `AbortController` cancellation, Load More pagination, mobile List/Map toggle, and desktop sticky split view
- `components/explore/SearchBar.jsx`, `CategoryTabs.jsx`, `ExploreEmpty.jsx`, `PlaceCard.jsx`, `ResultsList.jsx`
- `components/explore/PlaceDrawer.jsx` — native `<dialog>` drawer loading place details on demand with safe external links

## Map

The interactive map uses `react-map-gl/maplibre` + `maplibre-gl` with Geoapify vector tiles (`osm-bright` in light mode, `dark-matter-brown` in dark mode) and is loaded strictly in the browser via `next/dynamic` (`ssr: false`).

### Setup

1. Create a browser-only Geoapify API key in the Geoapify dashboard and restrict it to `http://localhost:3000` (and your production domain later). Never put your backend Geoapify key in `web/`.
2. Set `NEXT_PUBLIC_GEOAPIFY_MAP_KEY=<your-key>` in `web/.env.local` and restart `npm run dev`.
3. Preview the map demo at `/styleguide/map`.

### Using `MapPanelLazy`

Always import `components/map/MapPanelLazy.jsx` (never import `MapPanel.jsx` directly in pages) so MapLibre is excluded from SSR and non-map bundles:

| Prop | Type | Default | Description |
| --- | --- | --- | --- |
| `stops` | `Array<{id, name, lat, lon, day, order}>` | `[]` | Numbered pins coloured by day |
| `routes` | `Array<{day, coordinates}>` | `[]` | Day routes in `[lon, lat]` order |
| `selectedDay` | `number \| "all" \| null` | `null` | Filters visible pins/routes and fits bounds |
| `highlightedStopId` | `string \| null` | `null` | Enlarges the matching pin with a saffron ring |
| `onStopClick` | `(stop) => void` | `undefined` | Pin click callback |
| `onStopHover` | `(stopId \| null) => void` | `undefined` | Pin hover/focus callback |
| `height` | `number \| string` | `480` | Map container height (`px` or CSS value) |
| `className` | `string` | `undefined` | Extra classes for the wrapper |
| `ariaLabel` | `string` | `"Trip map"` | Accessible region label |
| `fitPadding` | `number` | `48` | Padding in pixels when fitting bounds |
| `fitRequest` | `number` | `0` | Increment to re-fit the map to visible stops |

## Planner pages

The AI trip planner UI lives at `/plan` and `/plan/[sessionId]`, using SWR (`lib/swr.js`) backed by `apiFetch` (`lib/api/plan.js`):

```text
submit (/plan) → POST /plan/generate → 202 { session_id }
                                              │
                                              ▼
                       /plan/[sessionId] polls GET every 2 s
                                 │            │            │
                                 ▼            ▼            ▼
                               READY     NEEDS_INPUT     FAILED
                         (itinerary+map) (answer→202) (retry/edit)
```

- `/plan` (`app/(app)/plan/page.jsx`): Reads `?q=` inside `<Suspense>`, prefills `NewPlanForm` without auto-submitting, and lists `RecentPlans` via SWR (`/plan/sessions?limit=5`).
- `/plan/[sessionId]` (`app/(app)/plan/[sessionId]/page.jsx`): Awaits `params` inside `<Suspense>`, validates UUID format, and renders `PlanSessionClient` with `data-full-bleed="true"` so `AppShell` removes the `max-w-6xl` container padding for the 3-pane desktop (`ChatPanel | ItineraryPanel | PlanMapPane`), 2-column tablet, and 3-tab mobile layout. Polling stops automatically once finished or after 3 minutes (with a manual "Check again" button).

## Itinerary panel

When a session reaches `READY`, `components/itinerary/ItineraryPanel.jsx` renders the full day-by-day view:
- `TripHeader`: trip title, place, formatted dates (`Dates not set` when omitted), traveller count, budget summary, **Copy as text** (plain-text clipboard summary via `lib/itinerary.js`), and **Print** (`@media print` in `app/globals.css` hides `data-print="hide"` shell/chat/map elements).
- `DayChips`: sticky horizontal day filter (`All days`, `Day 1`...) that scrolls to a day card, collapses non-selected days, and filters + re-fits the map (`selectedDay`).
- `DayCard`, `WeatherChip`, `TravelConnector`, and `StopCard`: coloured pin badges matching map pins, time ranges, per-person cost badges (`Free`, `~₹X`, or `Verified`), expandable notes, map hover/focus/click highlight sync, and **Details** opening `PlaceDrawer` (or OpenStreetMap fallback when `place_id` is null).
- `BudgetSection` & `NoticeBox`: CSS bar breakdown (`Stay`, `Food`, `Transport`, `Activities`, `Other`) plus warnings and assumptions.
- **Road routes & legend (`PlanMapPane`, `MapPanel`, `MapLegend`)**: `snapshotToRoutes()` extracts each day's backend-saved `route` (`"osrm"` renders solid coloured road lines with `Routes © OSRM` attribution; `"estimate"` or legacy snapshots without `route` render dashed lines). Selecting a day fades non-selected routes/pins (`dimOtherDays`), fits both stops and route geometry (`computeBounds`), and links with `MapLegend` and hover/focus `StopMarker` tooltips.

## Trips & Save-to-trip

- **Saving a plan (`ApplyDialog`)**: On a `READY` plan session, **Save to trip** opens `ApplyDialog` (backed by `lib/api/trips.js`), letting the user create a new trip or append days to an editable existing trip, handling `409 day_conflict` inline with a **Replace days** retry and `409 already_applied` cleanly. Once applied, the header swaps to an **Open trip** button with a **Saved** badge (or **Update trip** when the plan changes later).
- **Trips hub (`/trips`), `/trips/[tripId]`, & Home (`/dashboard`)**: `TripsHub` syncs URL `tab` (`upcoming` / `past` / `undated`) and debounced `q` search with `GET /api/v1/trips`, renders `TripCard` tiles (`TripCover` SVG art via `coverArtFor()`, `TripStatusPill`, role badges, `peopleLabel`), and pairs with `PlanSessionList` (`PlanSessionCard` + `RenamePlanDialog` / `DeletePlanDialog`, also reused in `RecentPlans`). `/trips/[tripId]` (`TripClient` + `TripDetailTabs`) switches via `?tab=plan|map|travel|budget|details`: **Plan** renders `EditablePlan` (`@dnd-kit` mouse/touch/keyboard drag-to-reorder & cross-day moves, `Move` buttons, debounced inline time/duration, `StopEditDialog`, `AddStopDialog` place search + custom `MapPanelLazy` `onMapClick` pin picker, day add/rename/delete, `StaleBanner`) for `OWNER`/`EDITOR` and read-only `ItineraryPanel` for `VIEWER`; **Map** shows `PlanMapPane`; **Flights & stays** (`components/travel/FlightsAndStaysTab.jsx` + `lib/api/travel.js` + `lib/travel.js`) renders the `TEST MODE` banner, date-mismatch notices, saved Duffel test offers with expiry/refresh, Indian `AirportInput` search (`FlightSearchForm` + `FlightResults` + `FlightOfferCard`), and `StaysSection` + `StayDialog` (`Search stays` via Geoapify or manual entry); **Budget** (`components/budget/BudgetTab.jsx`, `BudgetSummary`, `CategoryBars`, `PlannedVsSpent`, `PerDayList`, `ExpenseList`, `ExpenseDialog`, `BudgetLimitDialog`, `UnconvertedNotice` + `lib/budget.js` + `lib/api/budget.js`) displays live server-computed planned/booked/spent totals, category bars with striped estimated vs solid real segments, expenses CRUD, ECB FX notices, and stale-checked budget limits; **Details** renders `TripDetailsForm`. On `/dashboard`, `UpNextCard`, `ContinuePlanningCard`, and `DashboardOnboardingCard` (when `onboarding_done` is false and not skipped) highlight upcoming trips, unsaved plans, and personalization.
- **Onboarding & Personalization (`/onboarding`, `/profile`, `/plan/[sessionId]`)**: `app/(app)/onboarding/page.jsx` wraps `QuizClient` (`QuizProgress`, `QuizStep`, `ChoiceChip`, `QuizSummary`, `lib/travelStyle.js`, `lib/api/travelProfile.js`) inside `<Suspense>`; post-signup email confirmation redirects through `/auth/callback?next=/onboarding?next=/dashboard`; skipping sets `travio_onboarding_skipped=1`; `/profile` includes `TravelStyleSection` to edit/reset preferences; `PlanSessionClient` passes `planned_for` to `TripHeader`, and `StopCard` displays optional `Why: ...` cues.
- **Chat Edits, Diff & Undo**: On a `READY` plan, `AnswerBox` and `EditChips` submit edit requests (`kind="edit"`) while dimming the existing itinerary/map with `"Updating your plan…"`. When `current_version` increases, `PlanSessionClient` fetches the previous version via `getVersion()`, computes `diffItineraries()` (`lib/planDiff.js`), renders `ChangesBanner` with **Undo** (`undoPlan()`), and highlights changed `StopCard` rows with `New` / `Moved` / `Time changed` badges.
- **Saved Places (`/saved`, `HeartButton`, & Planning Integration)**: `lib/saved.js` computes deterministic `savedKey()` identifiers (`geo:` / `pt:`) matching `backend/app/services/saved_places.py`. `useSavedPlaces` (`components/saved/useSavedPlaces.js`) batches `/me/saved-places/lookup` checks per list (`ResultsList`, `ItineraryPanel`, `EditablePlan`, and `PlaceDrawer`) with optimistic heart toggles and `"Add to collection"` toast actions (`SaveToCollectionPopover`). `/saved` (`app/(app)/saved/page.jsx` + `SavedClient`) filters client-side by collection, city, category, and search query from DB snapshots without calling Geoapify, pairs city groups with `MapPanelLazy`, supports `SavedEditDialog` and `AddToTripDialog` (with automatic `409 stale` reload + retry), and `NewPlanForm` adds `"Use my saved places"` when `collections.all > 0` or requested in prompt text.
- **Invites, People Tab & View-Only Mode (`/invite/[token]`, `/trips/[tripId]?tab=people`)**: `lib/permissions.js` (`ROLE_RANK`, `canEdit`, `canManage`, `roleLabel`), `lib/invite.js` (`inviteUrl`, `expiryLabel`, `inviteStatus`, `inviteErrorMessage`), and `lib/api/invites.js` + `lib/api/members.js` back `PeopleTab` (`MemberRow`, `InviteDialog`, `InviteList`, `LeaveTripDialog`) and `/invite/[token]` (`InviteAccept` inside `<Suspense>` with `noindex` and `no-referrer`, protected by `proxy.js`). When `!canEdit(trip.my_role)`, `TripClient` displays `ViewOnlyBanner`, `EditablePlan` switches to read-only `ItineraryPanel`, editing/booking/expense/budget controls and `FlightSearchForm` are hidden (keeping personal heart toggles, stop likes, and comment threads visible), `TripCard` surfaces shared role badges with `Shared by {owner_name}`, and `409 stale` reloads the latest trip with a clear toast across tabs.
- **Comments & Stop Votes (`/trips/[tripId]`)**: `lib/social.js`, `lib/api/social.js`, `components/ui/useNow.js`, `useTripSocial` (10 s SWR poll on `GET /trips/{id}/social`), `useComments` (10 s SWR poll while open), `VoteButton` (44 px target on `EditableStop` & trip `StopCard`, hidden on `/plan`), `DayCommentsButton` (with `localStorage` unread dot), `DayCommentsDialog`, and `PeopleTab` Trip chat (`dayId="general"`) allow every member to vote and discuss in plain text without affecting `trips.updated_at`.
- **Public Share Page (`/share/[token]` & `PublicLinkSection`)**: `lib/share.js`, `lib/api/sharing.js`, `lib/share.server.js` (`react.cache` + `cache: "no-store"`), `PublicLinkSection` + `ResetLinkDialog` inside `PeopleTab`, and `app/share/[token]/page.jsx` (outside `app/(app)/` and excluded from `proxy.js` and `app/robots.js` alongside `/invite/`). `SharedTripView` reuses `ItineraryPanel` (`variant="public"`, hiding hearts, votes, comments, notes, and `/saved/lookup` calls) alongside `PlanMapPane`, Copy as text, Print, and a `"Plan your own trip with Travio"` link to `/plan?q=...`.
