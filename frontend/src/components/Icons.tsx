import type { SVGProps } from "react";
import type { WeatherIconKind } from "../lib/weather";

type P = SVGProps<SVGSVGElement> & { size?: number };

const Stroke = ({ size = 20, children, ...rest }: P) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
    {...rest}
  >
    {children}
  </svg>
);

export const IconHome = (p: P) => (
  <Stroke {...p}>
    <path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" />
  </Stroke>
);
export const IconPin = (p: P) => (
  <Stroke {...p}>
    <path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z" />
    <circle cx="12" cy="9.5" r="2.5" />
  </Stroke>
);
export const IconChart = (p: P) => (
  <Stroke {...p}>
    <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" />
  </Stroke>
);
export const IconInfo = (p: P) => (
  <Stroke {...p}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 11v5M12 8h.01" />
  </Stroke>
);
export const IconSearch = (p: P) => (
  <Stroke {...p}>
    <circle cx="11" cy="11" r="7" />
    <path d="m20 20-3.5-3.5" />
  </Stroke>
);
export const IconRefresh = (p: P) => (
  <Stroke {...p}>
    <path d="M20 11a8 8 0 0 0-14.9-3.5M4 4v4h4M4 13a8 8 0 0 0 14.9 3.5M20 20v-4h-4" />
  </Stroke>
);
export const IconDrop = (p: P) => (
  <Stroke {...p}>
    <path d="M12 3s6 6.4 6 11a6 6 0 0 1-12 0c0-4.6 6-11 6-11z" />
  </Stroke>
);
export const IconWind = (p: P) => (
  <Stroke {...p}>
    <path d="M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8" />
  </Stroke>
);
export const IconUmbrella = (p: P) => (
  <Stroke {...p}>
    <path d="M12 3a9 9 0 0 1 9 9H3a9 9 0 0 1 9-9zM12 12v7a2 2 0 0 0 4 0" />
  </Stroke>
);
export const IconCpu = (p: P) => (
  <Stroke {...p}>
    <rect x="6" y="6" width="12" height="12" rx="2" />
    <path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4" />
  </Stroke>
);
export const IconGauge = (p: P) => (
  <Stroke {...p}>
    <path d="M4 18a9 9 0 1 1 16 0" />
    <path d="m12 14 4-5" />
    <circle cx="12" cy="14" r="1.2" />
  </Stroke>
);
export const IconThermo = (p: P) => (
  <Stroke {...p}>
    <path d="M14 14.5V5a2 2 0 0 0-4 0v9.5a4 4 0 1 0 4 0z" />
    <path d="M12 9v7" />
  </Stroke>
);
export const IconAlert = (p: P) => (
  <Stroke {...p}>
    <path d="M12 3 2 20h20z" />
    <path d="M12 10v4M12 17h.01" />
  </Stroke>
);

const Cloud = ({ fill = "#D9DCE1" }: { fill?: string }) => (
  <path d="M17.5 19H7a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 9.5a4.75 4.75 0 0 1-.5 9.5z" fill={fill} />
);

/** Ikon cuaca berwarna (sama dengan desain Penpot). */
export function WeatherIcon({ kind, size = 40, title }: { kind: WeatherIconKind; size?: number; title?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" role="img" aria-label={title}>
      {kind === "sun" && (
        <>
          <circle cx="12" cy="12" r="5" fill="#F7B84B" />
          <path
            d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"
            stroke="#F7B84B"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </>
      )}
      {kind === "cloud" && <Cloud />}
      {kind === "partly" && (
        <>
          <circle cx="8" cy="8" r="4.5" fill="#F7B84B" />
          <g transform="translate(2 3) scale(0.92)">
            <Cloud />
          </g>
        </>
      )}
      {kind === "rain" && (
        <>
          <g transform="translate(0 -3)">
            <Cloud fill="#C9CED6" />
          </g>
          <path d="M8 19l-1 3M12 19l-1 3M16 19l-1 3" stroke="#5AA9F0" strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
      {kind === "heavy" && (
        <>
          <g transform="translate(0 -3)">
            <Cloud fill="#8F959E" />
          </g>
          <path
            d="M6.5 18.5l-1.2 3.5M10 18.5l-1.2 3.5M13.5 18.5l-1.2 3.5M17 18.5l-1.2 3.5"
            stroke="#3D8FE0"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </>
      )}
    </svg>
  );
}
