import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** The scanner's corner brackets from the logo, framing the sheet. Decorative. */
function Brackets() {
  const arm = "absolute size-4 border-foreground/70";
  return (
    <div aria-hidden className="pointer-events-none absolute -inset-3">
      <span className={cn(arm, "top-0 left-0 border-t-2 border-l-2 rounded-tl-sm")} />
      <span className={cn(arm, "top-0 right-0 border-t-2 border-r-2 rounded-tr-sm")} />
      <span className={cn(arm, "bottom-0 left-0 border-b-2 border-l-2 rounded-bl-sm")} />
      <span className={cn(arm, "right-0 bottom-0 border-r-2 border-b-2 rounded-br-sm")} />
    </div>
  );
}

const LINES = ["92%", "100%", "84%", "96%", "70%", "100%", "88%", "60%"];

/** Grey bars standing in for text; while reading, the highlighter sweeps across the third line. */
function Lines({ reading }: { reading: boolean }) {
  return (
    <div aria-hidden className="flex flex-col gap-3.5">
      {LINES.map((w, i) => (
        <div key={i} className="relative h-2.5 overflow-hidden rounded-full bg-paper-line" style={{ width: w }}>
          {reading && i === 2 && <span className="reading-line absolute inset-0 rounded-full bg-highlighter" />}
        </div>
      ))}
    </div>
  );
}

/**
 * The page as a sheet of paper under the scanner's brackets: the playground's one rich moment. Empty, reading
 * (placeholder lines with the highlighter moving over the line being read), or the text that was read.
 */
export function PaperSheet({ state, children, caption }: { state: "empty" | "reading" | "text"; children?: ReactNode; caption?: ReactNode }) {
  return (
    <figure className="mx-auto w-full max-w-xl">
      {/* The brackets frame the sheet itself, not its caption. */}
      <div className="relative">
        <Brackets />
        <div className="relative min-h-80 rounded-sm bg-paper px-8 py-10 text-highlighter-ink shadow-[0_1px_2px_rgb(0_0_0/0.06),0_8px_24px_rgb(0_0_0/0.06)] ring-1 ring-black/5">
          {state === "text" ? children : <Lines reading={state === "reading"} />}
        </div>
      </div>
      {caption && <figcaption className="mt-8 text-center text-sm text-muted-foreground">{caption}</figcaption>}
    </figure>
  );
}
