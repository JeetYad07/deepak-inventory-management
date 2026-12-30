import type { ReactNode } from "react";

export type Tab = "work" | "material" | "production" | "stock" | "wages";

const DRAWINGS: Record<Tab, ReactNode> = {
  // A pencil
  work: <path d="M4 20l1-5L16 4l4 4L9 19l-5 1zM13.5 6.5l4 4" />,
  // A box passed to a hand
  material: <path d="M7 3h10v8H7zM12 3v3M3 14h4l3 2h4a1.5 1.5 0 010 3h-4M14 17l5-3a1.6 1.6 0 012 2.5L15 21H3" />,
  // A factory
  production: <path d="M3 21V10l6 4v-4l6 4V3h4l2 18zM8 17.5h2M13 17.5h2" />,
  // Stacked boxes
  stock: <path d="M7.5 3h9v8h-9zM3 11h9v10H3zM12 11h9v10h-9zM12 3v2.5M7.5 11v2.5M16.5 11v2.5" />,
  // A rupee sign
  wages: <path d="M6 4h12M6 8.5h12M6 4h3.5a4.5 4.5 0 010 9H6l8 7.5" />,
};

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      className="icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

export const Tick = () => (
  <Icon>
    <path d="M4 12.5l5.5 5.5L20 6.5" />
  </Icon>
);

const ARROWS = { left: "M15 5l-7 7 7 7", right: "M9 5l7 7-7 7", down: "M5 9l7 7 7-7" };

export const ArrowIcon = ({ to }: { to: keyof typeof ARROWS }) => (
  <Icon>
    <path d={ARROWS[to]} />
  </Icon>
);

export const WarningIcon = () => (
  <Icon>
    <path d="M12 4l9 16H3zM12 10v4.5M12 17.4v.1" />
  </Icon>
);

/** Crossed out while the password can be read, because a tap then hides it. */
export const EyeIcon = ({ crossed }: { crossed: boolean }) => (
  <Icon>
    <path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z" />
    {crossed && <path d="M4 4l16 16" />}
  </Icon>
);

export const FactoryIcon = () => <Icon>{DRAWINGS.production}</Icon>;

export const HomeIcon = () => (
  <Icon>
    <path d="M3 11.5L12 4l9 7.5M6 9.5V20h12V9.5M10 20v-6h4v6" />
  </Icon>
);

export const PersonIcon = () => (
  <Icon>
    <path d="M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0" />
  </Icon>
);

export const TabIcon = ({ tab }: { tab: Tab }) => <Icon>{DRAWINGS[tab]}</Icon>;
