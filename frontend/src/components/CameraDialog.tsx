import { useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n";

/** Takes one photo with the device camera (getUserMedia) and returns it as a PNG file. */
export default function CameraDialog({ onCapture, onClose }: { onCapture: (file: File) => void; onClose: () => void }) {
  const { t } = useI18n();
  const video = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<"starting" | "live" | "denied">("starting");

  useEffect(() => {
    let stream: MediaStream | null = null;
    let live = true;
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: "environment", width: { ideal: 1920 } }, audio: false })
      .then((s) => {
        if (!live) return s.getTracks().forEach((tr) => tr.stop());
        stream = s;
        if (video.current) video.current.srcObject = s;
        setState("live");
      })
      .catch(() => live && setState("denied"));
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      live = false;
      stream?.getTracks().forEach((tr) => tr.stop());
      window.removeEventListener("keydown", onKey);
    };
  }, [onClose]);

  function capture() {
    const v = video.current;
    if (!v || !v.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = v.videoWidth;
    canvas.height = v.videoHeight;
    canvas.getContext("2d")?.drawImage(v, 0, 0);
    canvas.toBlob((blob) => {
      if (blob) onCapture(new File([blob], `camera-${Date.now()}.png`, { type: "image/png" }));
    }, "image/png");
  }

  return (
    <div className="dialog-backdrop" onClick={onClose}>
      <div
        className="dialog card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="camera-title"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="camera-title">{t("camera.title")}</h2>
        <div className="camera-view">
          <video ref={video} autoPlay playsInline muted />
          {state === "starting" && <span className="camera-status">{t("camera.starting")}</span>}
          {state === "denied" && <span className="camera-status">{t("camera.denied")}</span>}
        </div>
        <p className="muted small">{t("new.cameraNote")}</p>
        <div className="row">
          <button type="button" className="btn primary" onClick={capture} disabled={state !== "live"} autoFocus>
            {t("camera.capture")}
          </button>
          <button type="button" className="btn" onClick={onClose}>
            {t("camera.cancel")}
          </button>
        </div>
      </div>
    </div>
  );
}
