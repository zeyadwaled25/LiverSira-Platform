// The New case form, kept above the routes so its inputs survive a trip to Case review and back
// ("Try again", "Upload another image", "Add a report").
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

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
