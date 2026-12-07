"use client";

import { useEffect, useRef, useState } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";

/** The drawing data in src/data/indiaStates.json. */
export interface MapShape {
  width: number;
  height: number;
  projection: { lonMin: number; yTop: number; scale: number; pad: number };
  states: { name: string; d: string; box: number[] }[];
}

/** A city dot. x and y are in the map's own units (see `project`). */
export interface MapPlace {
  name: string;
  state: string;
  x: number;
  y: number;
  eventCount: number;
  venueCount: number;
}

/** How the map is moved and zoomed: every point is drawn at (x + k * point). */
export interface MapView {
  k: number;
  x: number;
  y: number;
}

export const HOME_VIEW: MapView = { k: 1, x: 0, y: 0 };
const MAX_ZOOM = 8;

/** Latitude and longitude to map units. The same Mercator projection the shapes were drawn with. */
export function project(shape: MapShape, lat: number, lon: number): { x: number; y: number } {
  const { lonMin, yTop, scale, pad } = shape.projection;
  const rad = Math.PI / 180;
  return {
    x: pad + (lon - lonMin) * rad * scale,
    y: pad + (yTop - Math.log(Math.tan(Math.PI / 4 + (lat * rad) / 2))) * scale,
  };
}

/** Keep the zoom in range and the map inside its frame. */
export function clampView(view: MapView, shape: MapShape): MapView {
  const k = Math.min(MAX_ZOOM, Math.max(1, view.k));
  return {
    k,
    x: Math.min(0, Math.max(shape.width - k * shape.width, view.x)),
    y: Math.min(0, Math.max(shape.height - k * shape.height, view.y)),
  };
}

/** The view that puts the point (cx, cy) in the middle at zoom k. */
export function centredOn(shape: MapShape, cx: number, cy: number, k: number): MapView {
  return clampView({ k, x: shape.width / 2 - k * cx, y: shape.height / 2 - k * cy }, shape);
}

interface IndiaMapProps {
  shape: MapShape;
  places: MapPlace[];
  view: MapView;
  onView: (view: MapView) => void;
  activePlace: string | null;
  activeState: string | null;
  /** The city whose row is hovered in the list beside the map. */
  hotPlace: string | null;
  onHot: (name: string | null) => void;
  onPlace: (name: string) => void;
  onState: (name: string) => void;
  onReset: () => void;
}

export default function IndiaMap({
  shape,
  places,
  view,
  onView,
  activePlace,
  activeState,
  hotPlace,
  onHot,
  onPlace,
  onState,
  onReset,
}: IndiaMapProps) {
  const frameRef = useRef<HTMLDivElement>(null);
  // Map units per screen pixel. Dots and labels are sized with it so they stay the same size on any screen.
  const [unit, setUnit] = useState(shape.width / 560);
  const [seen, setSeen] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [hoverState, setHoverState] = useState<string | null>(null);
  const drag = useRef<{ id: number; startX: number; startY: number; view: MapView; moved: boolean } | null>(null);
  // Fingers on the map, for dragging and for pinching with two fingers.
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef<{ distance: number; view: MapView; x: number; y: number } | null>(null);
  const justDragged = useRef(false);

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return;
    const resize = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width > 0) setUnit(shape.width / entry.contentRect.width);
    });
    resize.observe(frame);
    // The dots appear when the map scrolls into view, not while it is still off screen.
    const appear = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setSeen(true);
          appear.disconnect();
        }
      },
      { threshold: 0.3 }
    );
    appear.observe(frame);
    return () => {
      resize.disconnect();
      appear.disconnect();
    };
  }, [shape.width]);

  // Drag to move the map once it is zoomed in, with the mouse or one finger. Two fingers
  // pinch to zoom. While the map is not zoomed in, one finger scrolls the page as usual.
  const toMap = (clientX: number, clientY: number, svg: SVGSVGElement) => {
    const box = svg.getBoundingClientRect();
    return { x: (clientX - box.left) * unit, y: (clientY - box.top) * unit };
  };

  const endGesture = () => {
    const moved = drag.current?.moved || pinch.current !== null;
    drag.current = null;
    pinch.current = null;
    setDragging(false);
    if (!moved) return;
    // The click that ends a drag should not select the state under the pointer.
    justDragged.current = true;
    setTimeout(() => (justDragged.current = false), 0);
  };

  const handlePointerDown = (event: React.PointerEvent<SVGSVGElement>) => {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      const middle = toMap((a.x + b.x) / 2, (a.y + b.y) / 2, event.currentTarget);
      drag.current = null;
      pinch.current = { distance: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)), view, ...middle };
      for (const id of pointers.current.keys()) event.currentTarget.setPointerCapture(id);
      return;
    }
    if (pointers.current.size === 1 && view.k > 1) {
      drag.current = { id: event.pointerId, startX: event.clientX, startY: event.clientY, view, moved: false };
    }
  };

  const handlePointerMove = (event: React.PointerEvent<SVGSVGElement>) => {
    if (!pointers.current.has(event.pointerId)) return;
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });

    const start = pinch.current;
    if (start && pointers.current.size >= 2) {
      const [a, b] = [...pointers.current.values()];
      const k = start.view.k * (Math.hypot(a.x - b.x, a.y - b.y) / start.distance);
      const middle = toMap((a.x + b.x) / 2, (a.y + b.y) / 2, event.currentTarget);
      // Keep the spot that was between the fingers under the fingers.
      const spotX = (start.x - start.view.x) / start.view.k;
      const spotY = (start.y - start.view.y) / start.view.k;
      setDragging(true);
      onView(clampView({ k, x: middle.x - k * spotX, y: middle.y - k * spotY }, shape));
      return;
    }

    const current = drag.current;
    if (!current || current.id !== event.pointerId) return;
    const dx = event.clientX - current.startX;
    const dy = event.clientY - current.startY;
    if (!current.moved) {
      if (Math.hypot(dx, dy) < 4) return;
      current.moved = true;
      setDragging(true);
      event.currentTarget.setPointerCapture(event.pointerId);
    }
    onView(clampView({ k: current.view.k, x: current.view.x + dx * unit, y: current.view.y + dy * unit }, shape));
  };

  const handlePointerEnd = (event: React.PointerEvent<SVGSVGElement>) => {
    pointers.current.delete(event.pointerId);
    if (pointers.current.size === 0 || pinch.current) endGesture();
  };

  const zoomBy = (factor: number) => {
    const cx = (shape.width / 2 - view.x) / view.k;
    const cy = (shape.height / 2 - view.y) / view.k;
    onView(centredOn(shape, cx, cy, view.k * factor));
  };

  const move = dragging ? undefined : "map-move";
  // On a phone the whole country is about 340 px wide, so the dots are drawn smaller to keep cities apart.
  const dotScale = shape.width / unit < 440 ? 0.72 : 1;

  return (
    <div ref={frameRef} className="relative select-none overflow-hidden rounded-card border border-white/10 bg-[#202328]">
      <svg
        viewBox={`0 0 ${shape.width} ${shape.height}`}
        role="group"
        aria-label="Map of India. Each dot is a city with events or venues."
        className={`block h-auto w-full ${view.k > 1 ? (dragging ? "cursor-grabbing" : "cursor-grab") : ""}`}
        // Zoomed in, a finger moves the map. Not zoomed, it scrolls the page, and two fingers still pinch.
        style={{ touchAction: view.k > 1 ? "none" : "pan-y" }}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerEnd}
        onPointerCancel={handlePointerEnd}
      >
        <g className={move} style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.k})` }}>
          {shape.states.map((state) => (
            <path
              key={state.name}
              d={state.d}
              className="map-state"
              data-active={state.name === activeState}
              onMouseEnter={() => setHoverState(state.name)}
              onMouseLeave={() => setHoverState(null)}
              onClick={() => {
                if (!justDragged.current) onState(state.name);
              }}
            />
          ))}
        </g>

        {places.map((place, index) => {
          const active = place.name === activePlace;
          const hot = place.name === hotPlace;
          const hasEvents = place.eventCount > 0;
          const radius = (hasEvents ? 11 : 5.5) * unit * dotScale;
          const summary = [
            hasEvents ? `${place.eventCount} ${place.eventCount === 1 ? "event" : "events"}` : null,
            place.venueCount > 0 ? `${place.venueCount} ${place.venueCount === 1 ? "venue" : "venues"}` : null,
          ]
            .filter(Boolean)
            .join(", ");
          return (
            // The outer group follows the map as it moves. The inner one is the button.
            <g
              key={place.name}
              className={move}
              style={{ transform: `translate(${view.x + view.k * place.x}px, ${view.y + view.k * place.y}px)` }}
            >
              <g
                role="button"
                tabIndex={0}
                aria-label={`${place.name}: ${summary}`}
                aria-pressed={active}
                className="map-dot"
                data-seen={seen}
                data-on={active || hot}
                style={{ animationDelay: `${Math.min(index, 14) * 45}ms` }}
                onClick={() => {
                  if (!justDragged.current) onPlace(place.name);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onPlace(place.name);
                  }
                }}
                onMouseEnter={() => onHot(place.name)}
                onMouseLeave={() => onHot(null)}
                onFocus={() => onHot(place.name)}
                onBlur={() => onHot(null)}
              >
                {active && <circle r={radius} className="map-pulse" />}
                <circle r={20 * unit * dotScale} fill="transparent" />
                <circle
                  r={radius}
                  className={hasEvents ? "map-dot-core" : "map-dot-core map-dot-quiet"}
                  strokeWidth={(hasEvents ? 3 : 2) * unit}
                />
                {hasEvents && (
                  <text className="map-dot-count" fontSize={12 * unit * dotScale} dy="0.36em" textAnchor="middle">
                    {place.eventCount}
                  </text>
                )}
                {(active || hot || view.k >= 2.4) && (
                  <text
                    className="map-label"
                    x={radius + 7 * unit}
                    dy="0.34em"
                    fontSize={13 * unit}
                    strokeWidth={4 * unit}
                  >
                    {place.name}
                  </text>
                )}
              </g>
            </g>
          );
        })}
      </svg>

      <p
        className={`pointer-events-none absolute left-3 top-3 rounded-control bg-night/85 px-2.5 py-1 text-sm text-night-ink transition-opacity duration-150 ${
          hoverState || activeState ? "opacity-100" : "opacity-0"
        }`}
        aria-hidden
      >
        {hoverState ?? activeState ?? ""}
      </p>

      <div className="absolute bottom-3 right-3 flex flex-col overflow-hidden rounded-control border border-white/15 bg-night-2">
        <button type="button" onClick={() => zoomBy(1.6)} disabled={view.k >= MAX_ZOOM} className="map-tool" aria-label="Zoom in">
          <Plus className="h-4 w-4" aria-hidden />
        </button>
        <button type="button" onClick={() => zoomBy(1 / 1.6)} disabled={view.k <= 1} className="map-tool border-t border-white/15" aria-label="Zoom out">
          <Minus className="h-4 w-4" aria-hidden />
        </button>
        <button type="button" onClick={onReset} disabled={view.k === 1 && !activePlace && !activeState} className="map-tool border-t border-white/15" aria-label="Show all of India">
          <RotateCcw className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}
