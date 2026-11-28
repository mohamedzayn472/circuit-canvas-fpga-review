"use client";
/* Circuit Canvas shell: exposes all 9 verified routes across desktop topbar, Jump palette, and mobile dock. */
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const navigation = [
  { href: "/", label: "Overview", index: "01" },
  { href: "/predict", label: "Inference", index: "02" },
  { href: "/dashboard", label: "Analysis", index: "03" },
  { href: "/faithfulness", label: "Faithfulness", index: "04" },
  { href: "/validation", label: "Validation", index: "05" },
  { href: "/model-comparison", label: "Models", index: "06" },
  { href: "/learning-curve", label: "Curves", index: "07" },
  { href: "/latency", label: "Latency", index: "08" },
  { href: "/docs", label: "Methods", index: "09" },
];

function CircuitMark() {
  return (
    <svg className="cc-mark" viewBox="0 0 42 42" aria-hidden="true">
      <path d="M5 9h11v8h10v-7h11M5 33h10v-9h12v9h10M16 13v16M26 12v10" />
      <circle cx="5" cy="9" r="2" />
      <circle cx="37" cy="10" r="2" />
      <circle cx="5" cy="33" r="2" />
      <circle cx="37" cy="33" r="2" />
      <circle cx="21" cy="21" r="3" />
    </svg>
  );
}

export default function ObservatoryShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [commandOpen, setCommandOpen] = useState(false);
  const [reduceMotion, setReduceMotion] = useState(false);

  useEffect(() => {
    try {
      if (window.localStorage.getItem("aichd-reduce-motion") === "true") setReduceMotion(true);
    } catch {
      // Ignore storage restrictions
    }
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle("cc-motion-reduced", reduceMotion);
    try {
      window.localStorage.setItem("aichd-reduce-motion", String(reduceMotion));
    } catch {
      // Ignore storage restrictions
    }
  }, [reduceMotion]);
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen(true);
      }
      if (event.key === "Escape") setCommandOpen(false);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const navigate = (href: string) => {
    setCommandOpen(false);
    router.push(href);
  };

  return (
    <div className="cc-shell">
      <header className="cc-topbar">
        <Link href="/" className="cc-brand" aria-label="AICHD Circuit Canvas home">
          <CircuitMark />
          <span>
            <b>AICHD</b>
            <small>Circuit Canvas</small>
          </span>
        </Link>
        <nav className="cc-nav" aria-label="Primary navigation">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={pathname === item.href ? "active" : ""}
              aria-current={pathname === item.href ? "page" : undefined}
            >
              <em>{item.index}</em>
              <span>{item.label}</span>
            </Link>
          ))}
        </nav>
        <div className="cc-topbar-actions">
          <button
            type="button"
            className="cc-motion-toggle"
            onClick={() => setReduceMotion((value) => !value)}
            aria-pressed={reduceMotion}
            title="Toggle decorative motion"
          >
            <i className={reduceMotion ? "paused" : ""} />
            {reduceMotion ? "Motion off" : "Motion on"}
          </button>
          <button
            type="button"
            className="cc-command-trigger"
            onClick={() => setCommandOpen(true)}
            aria-label="Open 9-route quick navigation"
            title="Jump to any of the 9 AICHD routes"
          >
            <span>Routes</span>
            <kbd>⌘K</kbd>
          </button>
        </div>
      </header>
      <main className="cc-main">{children}</main>
      <nav className="cc-mobile-dock" aria-label="Mobile navigation">
        {navigation.slice(0, 3).map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={pathname === item.href ? "active" : ""}
            aria-current={pathname === item.href ? "page" : undefined}
          >
            <em>{item.index}</em>
            <span>{item.label}</span>
          </Link>
        ))}
        <button
          type="button"
          onClick={() => setCommandOpen(true)}
          aria-label="Open all 9 routes"
          style={{
            display: "grid",
            minHeight: "49px",
            placeContent: "center",
            gap: "3px",
            color: "#14233f",
            fontSize: "8px",
            textAlign: "center",
            background: "transparent",
            border: "0",
          }}
        >
          <em style={{ color: "#f04b38", fontSize: "7px", fontStyle: "normal" }}>ALL 9</em>
          <span>Routes</span>
        </button>
      </nav>
      {commandOpen && (
        <div className="cc-command-backdrop" role="presentation" onMouseDown={() => setCommandOpen(false)}>
          <section
            className="cc-command-palette"
            role="dialog"
            aria-modal="true"
            aria-label="Quick navigation"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <header>
              <span>ROUTE BOARD (ALL 9 SURFACES)</span>
              <button type="button" onClick={() => setCommandOpen(false)} aria-label="Close quick navigation">
                Esc
              </button>
            </header>
            <p>Jump to any AICHD Circuit Canvas workbench or empirical study surface.</p>
            <div>
              {navigation.map((item) => (
                <button
                  type="button"
                  key={item.href}
                  onClick={() => navigate(item.href)}
                  aria-current={pathname === item.href ? "page" : undefined}
                >
                  <em>{item.index}</em>
                  <span>{item.label}</span>
                  <small>{pathname === item.href ? "Current" : "Open"}</small>
                </button>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
