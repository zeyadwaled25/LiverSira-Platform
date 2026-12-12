import Constants from "expo-constants";
import { Platform } from "react-native";

// The web version is served by the API itself (/app on the Space, added to an iPhone's home screen),
// so in a browser it calls the server it came from.
const sameServer = Platform.OS === "web" && typeof window !== "undefined" ? window.location.origin : null;

/** The API the app talks to: `EXPO_PUBLIC_API_URL` when set (a local backend while developing); in a
 * browser, the server the page came from; else `expo.extra.apiUrl` in app.json (the demo on Hugging Face). */
export const API_URL: string = (
  process.env.EXPO_PUBLIC_API_URL ||
  sameServer ||
  (Constants.expoConfig?.extra?.apiUrl as string | undefined) ||
  "https://zeyadwaled-liversira.hf.space"
).replace(/\/$/, "");

/** The web app on the same server, for what stays on the web (administration, invitation links). */
export const WEB_URL = API_URL;
