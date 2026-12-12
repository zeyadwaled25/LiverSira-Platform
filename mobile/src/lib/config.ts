import Constants from "expo-constants";

/** The API the app talks to: `EXPO_PUBLIC_API_URL` when set (a local backend while developing), else
 * `expo.extra.apiUrl` in app.json (the demo on Hugging Face). */
export const API_URL: string = (
  process.env.EXPO_PUBLIC_API_URL ||
  (Constants.expoConfig?.extra?.apiUrl as string | undefined) ||
  "https://zeyadwaled-liversira.hf.space"
).replace(/\/$/, "");

/** The web app on the same server, for what stays on the web (administration, invitation links). */
export const WEB_URL = API_URL;
