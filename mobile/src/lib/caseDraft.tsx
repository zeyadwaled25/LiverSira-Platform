// The New case form, kept above the screens so its inputs survive a trip to Case review and back
// ("Upload another image", "Add a report"). It is emptied once a case is saved and when the user signs
// out; it is never written to storage.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { PickedImage } from "./api";
import { useAuth } from "./auth";

export interface CaseDraft {
  image: PickedImage | null;
  report: string;
  sameExam: boolean;
  patientId: number | null;
}

interface DraftState {
  draft: CaseDraft;
  setImage: (image: PickedImage | null) => void;
  setReport: (report: string) => void;
  setSameExam: (sameExam: boolean) => void;
  setPatientId: (id: number | null) => void;
  clear: () => void;
}

// A report added with an image is taken to be from the same examination unless the doctor says not.
const EMPTY: CaseDraft = { image: null, report: "", sameExam: true, patientId: null };
const DraftContext = createContext<DraftState | null>(null);

export function CaseDraftProvider({ children }: { children: ReactNode }) {
  const [draft, setDraft] = useState<CaseDraft>(EMPTY);
  const setImage = useCallback((image: PickedImage | null) => setDraft((d) => ({ ...d, image })), []);
  const setReport = useCallback((report: string) => setDraft((d) => ({ ...d, report })), []);
  const setSameExam = useCallback((sameExam: boolean) => setDraft((d) => ({ ...d, sameExam })), []);
  const setPatientId = useCallback((patientId: number | null) => setDraft((d) => ({ ...d, patientId })), []);
  const clear = useCallback(() => setDraft(EMPTY), []);

  // A draft belongs to whoever is signed in: signing out, or in as someone else, drops it.
  const { user } = useAuth();
  const owner = user?.id ?? null;
  const lastOwner = useRef(owner);
  useEffect(() => {
    if (lastOwner.current !== owner) clear();
    lastOwner.current = owner;
  }, [owner, clear]);

  const value = useMemo(
    () => ({ draft, setImage, setReport, setSameExam, setPatientId, clear }),
    [draft, setImage, setReport, setSameExam, setPatientId, clear],
  );
  return <DraftContext.Provider value={value}>{children}</DraftContext.Provider>;
}

export function useCaseDraft(): DraftState {
  const ctx = useContext(DraftContext);
  if (!ctx) throw new Error("useCaseDraft outside CaseDraftProvider");
  return ctx;
}
