# LiverSira AI — mobile app

The Android and iPhone app for doctors and patients, built with React Native and
[Expo](https://expo.dev) (SDK 58, Expo Router). It talks to the same REST API as the web app;
nothing in the backend changed for it. The admin's screens stay on the web: an admin who signs in
on the phone gets a link to the web app.

> Research prototype for a graduation project. Not a medical device; not for diagnosis or treatment.

| Who | Screens |
|---|---|
| Doctor | Sign in and sign up, dashboard, New case (camera or photos, the image checks, the optional report), the case result with the image and report tabs, zoom, review, History with search and filters, Patients and linking (Phase 2), verification, account |
| Patient | My care (doctors, consent), the reports doctors publish, account |

English and Arabic (right to left, IBM Plex Sans Arabic) switch from Account without a restart.

**Remember me** (ticked by default on the sign-in screen) keeps the sign-in on the phone for 30 days
(`LIVERSIRA_REMEMBER_DAYS` on the server); untick it on a shared phone and closing the app signs out.
"Sign out everywhere" in Account ends every remembered sign-in of the account at once.

**Continue with Google** appears when the server has Google sign-in set up ([DEPLOY.md](../DEPLOY.md#google-sign-in)).
It opens Google in the phone's browser and comes back to the app through `liversira://auth`; the web
version goes to Google and back to `/app/auth`. A Google account of another type (a patient on the
Doctor tab) is named, with a button to its tab. Account shows whether Google is linked, and sets or
changes the password.

**Offline**, kept small on purpose: the account, the dashboard's counts and the first page of History,
My care and My reports are saved in the app's private cache folder (not in iCloud or Google backups).
With no connection, or while the demo server wakes up, the app opens with the remembered account and
shows those copies, marked "You are offline" with the time they were saved. Copies older than 7 days are
not shown. Case details, images, report text and patient records are never saved, and nothing is sent
offline: a new case, a review or a link needs the server. Everything saved is deleted on sign-out.

## Run it on your phone (Expo Go)

```bash
cd mobile
npm install
npx expo start
```

Install **Expo Go** from the App Store or Google Play, then scan the QR code (Camera app on iPhone,
Expo Go on Android). The phone and the computer must be on the same Wi-Fi; otherwise run
`npx expo start --tunnel`.

By default the app uses the deployed API (`https://zeyadwaled-liversira.hf.space`, set in
`app.json` under `extra.apiUrl`). To use a local backend, give the computer's address on the
network, not `localhost` (the phone is another device):

```bash
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000 npx expo start
```

`npx expo start --web` opens the same app in a browser, which is handy for a quick look; the
camera, secure storage and pinch zoom only behave like the real thing on a phone.

## iPhone: add the app to the home screen

Apple has no installable file like an `.apk`: a real iPhone app needs a paid Apple Developer account
(TestFlight or the App Store). Until then, the same app runs in Safari and installs to the home screen,
free. The Space serves it at **`/app`** (for the demo, https://zeyadwaled-liversira.hf.space/app):

1. Open that address in **Safari** on the iPhone (a hint on the sign-in screen says what to do).
2. Tap **Share**, then **Add to Home Screen**.
3. Open **LiverSira** from the home screen: full screen, with its icon, like an installed app.

The camera and photos work through Safari's picker. It is the same code as the Android app, built for
the web with `npm run build:web` (into `dist/`, for the `/app` folder); the deploy workflow and the
Docker image build it, and the API serves it next to the web app. In a browser the app calls the
server it was opened from.

## Android .apk without an Expo account

GitHub Actions builds an `.apk` on every change to `mobile/` on `main`
([android-apk.yml](../.github/workflows/android-apk.yml)), and you can start one by hand from the
Actions tab (**android-apk → Run workflow**). Each build is a release on the repository's
**Releases** page, and the newest is always at
https://github.com/zeyadwaled25/LiverSira-Platform/releases/latest/download/liversira.apk: open that
on the phone, download the `.apk` and allow "Install unknown apps".
It is signed with the fixed debug key, so a newer build installs over an older one; for the
Play Store, build with EAS below.

## Build installable apps (EAS)

Builds run on Expo's servers, so the iPhone build does not need a Mac. You need a free Expo
account (`npx eas-cli login`).

```bash
npx eas-cli build -p android --profile preview      # an .apk to install directly on Android
npx eas-cli build -p ios --profile preview          # an iPhone build for registered test devices
npx eas-cli build -p all --profile production       # store builds (.aab for Play, .ipa for the App Store)
```

iPhone builds outside Expo Go need an Apple Developer account (paid); `eas` asks for it and
creates the certificates. The profiles are in `eas.json`; the app id is `com.liversira.app`.

The first build asks two things: to create an EAS project (yes; it writes `extra.eas.projectId`
into `app.json`, so commit that change) and to create an Android keystore (yes, and let EAS keep
it: every later version must be signed with the same key to install over the old one). When the
build ends, open its link on the phone and install the `.apk`; Android asks you to allow
"Install unknown apps" for the browser or file manager.

A build calls the API in `app.json` (`extra.apiUrl`). An `EXPO_PUBLIC_API_URL=...` typed in your
terminal does not reach a build on Expo's servers: to point a build at another backend, set it in
the profile's `env` in `eas.json`, for example `"preview": { "env": { "EXPO_PUBLIC_API_URL": "https://..." } }`.

## Code

| Path | What |
|---|---|
| `src/app/` | Screens, one file per route (Expo Router): `doctor/` and `patient/` tabs, `case/[id]`, `patients/[id]`, `exam/[id]` |
| `src/components/` | Shared UI (buttons, cards, banners), the image checks, the report highlights, the zoom viewer, the review panel |
| `src/lib/` | API client, sign-in state, language and dates, the New case draft, theme |
| `src/shared/` | **Generated** copies of `frontend/src/strings.ts` and `frontend/src/apiTypes.ts` |

The words (English and Arabic) and the API types are shared with the web app. Change them in
`frontend/src/`, then run `npm run sync-shared` here; CI fails if the copies are stale. Words only
the phone needs (camera, permissions) are in `src/lib/mobileStrings.ts` under `m.*`.

## Checks

```bash
npm run typecheck
npm run lint
npm test
npm run check-shared
```
