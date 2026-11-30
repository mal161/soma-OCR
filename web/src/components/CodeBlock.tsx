import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** A terminal-style code block with a copy button. Always dark, like a terminal, in both themes. */
export function CodeBlock({ code, label, className }: { code: string; label: string; className?: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className={cn("overflow-hidden rounded-lg border border-terminal-line bg-terminal text-terminal-foreground", className)}>
      <div className="flex h-10 items-center justify-between border-b border-terminal-line pr-1.5 pl-4">
        <span className="font-mono text-xs text-terminal-muted">{label}</span>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          onClick={copy}
          aria-label={copied ? "Copied" : `Copy ${label}`}
          className="text-terminal-muted hover:bg-terminal-hover hover:text-terminal-foreground"
        >
          {copied ? <Check className="size-4" strokeWidth={1.5} /> : <Copy className="size-4" strokeWidth={1.5} />}
        </Button>
      </div>
      <pre className="overflow-x-auto p-4 font-mono text-[13px] leading-6">
        <code>{code}</code>
      </pre>
    </div>
  );
}
