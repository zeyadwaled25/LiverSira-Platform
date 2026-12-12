import { Redirect } from "expo-router";
import { useAuth } from "../lib/auth";

/** Where each account type starts. */
export default function Index() {
  const { user } = useAuth();
  if (!user) return <Redirect href="/sign-in" />;
  if (user.role === "DOCTOR") return <Redirect href="/doctor" />;
  if (user.role === "PATIENT") return <Redirect href="/patient" />;
  return <Redirect href="/admin" />;
}
