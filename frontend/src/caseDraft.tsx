// The New case form, kept above the routes so its inputs survive a trip to Case review and back
// ("Try again", "Upload another image", "Add a report"). It is emptied once a case is saved and when
// the user signs out; it is never written to storage.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useAuth } from "./auth";

export interface CaseDraft {
  file: File | null;
  preview: string | null;
  report: string;
  sameExam: boolean;
}

interface DraftState {
  draft: CaseDraft;
  setFile: (file: File | null) => void;
  setReport: (report: string) => void;
  setSameExam: (sameExam: boolean) => void;
  clear: () => void;
}

// A report added with an image is taken to be from the same examination unless the doctor says not.
const EMPTY: CaseDraft = { file: null, preview: null, report: "", sameExam: true };
const DraftContext = createContext<DraftState | null>(null);

export function CaseDraftProvider({ children }: { children: ReactNode }) {
  const [draft, setDraft] = useState<CaseDraft>(EMPTY);
  const preview = useRef<string | null>(null);

  // The preview URL is made and released here, outside the state updaters (which must stay pure).
  const swapPreview = useCallback((file: File | null) => {
    if (preview.current) URL.revokeObjectURL(preview.current);
    preview.current = file ? URL.createObjectURL(file) : null;
    return preview.current;
  }, []);
  const setFile = useCallback(
    (file: File | null) => {
      const url = swapPreview(file);
      setDraft((d) => ({ ...d, file, preview: url }));
    },
    [swapPreview],
  );
  const setReport = useCallback((report: string) => setDraft((d) => ({ ...d, report })), []);
  const setSameExam = useCallback((sameExam: boolean) => setDraft((d) => ({ ...d, sameExam })), []);
  const clear = useCallback(() => {
    swapPreview(null);
    setDraft(EMPTY);
  }, [swapPreview]);

  // A draft belongs to whoever is signed in: signing out, or in as someone else, drops it.
  const { user } = useAuth();
  const owner = user?.id ?? null;
  const lastOwner = useRef(owner);
  useEffect(() => {
    if (lastOwner.current !== owner) clear();
    lastOwner.current = owner;
  }, [owner, clear]);

  const value = useMemo(
    () => ({ draft, setFile, setReport, setSameExam, clear }),
    [draft, setFile, setReport, setSameExam, clear],
  );
  return <DraftContext.Provider value={value}>{children}</DraftContext.Provider>;
}

export function useCaseDraft(): DraftState {
  const ctx = useContext(DraftContext);
  if (!ctx) throw new Error("useCaseDraft outside CaseDraftProvider");
  return ctx;
}
