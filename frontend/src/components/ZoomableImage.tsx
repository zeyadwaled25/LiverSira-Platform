import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { useI18n } from "../i18n";

const MIN = 1;
const MAX = 8;
const STEP = 1.5;

interface View {
  scale: number;
  x: number; // translation in px, applied before the scale (transform-origin 0 0)
  y: number;
}

const FIT: View = { scale: 1, x: 0, y: 0 };

function clamp(view: View, width: number, height: number): View {
  const scale = Math.min(MAX, Math.max(MIN, view.scale));
  // Keep the zoomed image covering the frame: no empty space can be dragged into view.
  const minX = width - width * scale;
  const minY = height - height * scale;
  return { scale, x: Math.min(0, Math.max(minX, view.x)), y: Math.min(0, Math.max(minY, view.y)) };
}

/** An image the user can zoom (wheel, pinch, double-click, buttons, + and − keys) and pan
 *  (drag, arrow keys). The controls are always visible so the feature is easy to find. */
export default function ZoomableImage({ src, alt }: { src: string; alt: string }) {
  const { t } = useI18n();
  const frame = useRef<HTMLDivElement>(null);
  const [view, setView] = useState<View>(FIT);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef<{ distance: number; view: View } | null>(null);

  const size = () => {
    const rect = frame.current?.getBoundingClientRect();
    return { width: rect?.width ?? 0, height: rect?.height ?? 0, left: rect?.left ?? 0, top: rect?.top ?? 0 };
  };

  /** Zoom by ``factor`` keeping the point (px, py) of the frame still. */
  const zoomAt = useCallback((factor: number, px?: number, py?: number) => {
    setView((v) => {
      const { width, height } = size();
      const cx = px ?? width / 2;
      const cy = py ?? height / 2;
      const scale = Math.min(MAX, Math.max(MIN, v.scale * factor));
      const ratio = scale / v.scale;
      return clamp({ scale, x: cx - (cx - v.x) * ratio, y: cy - (cy - v.y) * ratio }, width, height);
    });
  }, []);

  const pan = useCallback((dx: number, dy: number) => {
    setView((v) => {
      const { width, height } = size();
      return clamp({ ...v, x: v.x + dx, y: v.y + dy }, width, height);
    });
  }, []);

  useEffect(() => setView(FIT), [src]);

  // A non-passive wheel listener, so zooming does not also scroll the page.
  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const { left, top } = size();
      zoomAt(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX - left, e.clientY - top);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [zoomAt]);

  function down(e: PointerEvent) {
    frame.current?.setPointerCapture?.(e.pointerId);
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      pinch.current = { distance: Math.hypot(a.x - b.x, a.y - b.y), view };
    }
  }

  function move(e: PointerEvent) {
    const last = pointers.current.get(e.pointerId);
    if (!last) return;
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 2 && pinch.current) {
      const [a, b] = [...pointers.current.values()];
      const { left, top, width, height } = size();
      const start = pinch.current.view;
      const scale = Math.min(
        MAX,
        Math.max(MIN, start.scale * (Math.hypot(a.x - b.x, a.y - b.y) / pinch.current.distance)),
      );
      const cx = (a.x + b.x) / 2 - left;
      const cy = (a.y + b.y) / 2 - top;
      const ratio = scale / start.scale;
      setView(clamp({ scale, x: cx - (cx - start.x) * ratio, y: cy - (cy - start.y) * ratio }, width, height));
    } else if (pointers.current.size === 1) {
      pan(e.clientX - last.x, e.clientY - last.y);
    }
  }

  function up(e: PointerEvent) {
    pointers.current.delete(e.pointerId);
    if (pointers.current.size < 2) pinch.current = null;
  }

  function key(e: KeyboardEvent) {
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [40, 0],
      ArrowRight: [-40, 0],
      ArrowUp: [0, 40],
      ArrowDown: [0, -40],
    };
    if (e.key === "+" || e.key === "=") zoomAt(STEP);
    else if (e.key === "-") zoomAt(1 / STEP);
    else if (e.key === "0") setView(FIT);
    else if (moves[e.key]) pan(...moves[e.key]);
    else return;
    e.preventDefault();
  }

  const zoomed = view.scale > 1.001;
  return (
    <div className="zoom">
      <div
        ref={frame}
        className={`zoom-frame${zoomed ? " zoomed" : ""}`}
        role="img"
        aria-label={`${alt}. ${t("zoom.region")}`}
        tabIndex={0}
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={up}
        onDoubleClick={(e) => {
          const { left, top } = size();
          if (zoomed) setView(FIT);
          else zoomAt(2.5, e.clientX - left, e.clientY - top);
        }}
        onKeyDown={key}
      >
        <img
          src={src}
          alt=""
          decoding="async"
          draggable={false}
          style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})` }}
        />
      </div>
      <div className="zoom-bar" dir="ltr">
        <button
          type="button"
          className="zoom-btn"
          onClick={() => zoomAt(1 / STEP)}
          disabled={!zoomed}
          aria-label={t("zoom.out")}
          title={t("zoom.out")}
        >
          −
        </button>
        <span className="zoom-level" aria-live="polite">
          {Math.round(view.scale * 100)}%
        </span>
        <button
          type="button"
          className="zoom-btn"
          onClick={() => zoomAt(STEP)}
          disabled={view.scale >= MAX}
          aria-label={t("zoom.in")}
          title={t("zoom.in")}
        >
          +
        </button>
        <button
          type="button"
          className="zoom-btn wide"
          onClick={() => setView(FIT)}
          disabled={!zoomed}
          title={t("zoom.reset")}
        >
          {t("zoom.reset")}
        </button>
      </div>
      <p className="zoom-hint">{t("zoom.hint")}</p>
    </div>
  );
}
