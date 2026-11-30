import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { CodeBlock } from "@/components/CodeBlock";
import { config } from "@/lib/config";
import { curlCommand } from "@/lib/ocr";
import { useHealth } from "@/lib/health";

const RESPONSE = `{
  "engine": "tesseract 5.5.0",
  "languages": "eng",
  "page_count": 1,
  "pages": [{ "number": 1, "text": "Receipt for forty thousand shillings", "confidence": 91.5 }],
  "text": "Receipt for forty thousand shillings",
  "confidence": 91.5,
  "duration_ms": 812
}`;

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 px-5 py-3.5 sm:grid-cols-[180px_1fr] sm:gap-6">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

/** What this instance is, what it can read, and how to call it. */
export function Overview() {
  const health = useHealth();
  const origin = window.location.origin;
  const status = health.state === "up" ? "Healthy" : health.state === "down" ? "Not responding" : "Checking";
  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-12 px-4 py-10 sm:px-8 sm:py-14">
      <section className="flex flex-col gap-5">
        <p className="text-sm text-muted-foreground">Overview</p>
        <h1 className="max-w-[22ch] text-3xl leading-tight font-semibold sm:text-4xl">
          Read the text in{" "}
          <mark className="rounded-[2px] bg-highlighter px-1.5 text-highlighter-ink [box-decoration-break:clone]">scanned documents</mark>
        </h1>
        <p className="max-w-[62ch] text-base leading-7 text-muted-foreground">
          Send a scanned PDF or a photo of a page and get its text back, page by page, with a confidence score. Nothing is
          stored. <span lang="sw">Soma</span> is Swahili for “read”.
        </p>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <Button asChild>
            <Link to="/playground">Try a document</Link>
          </Button>
          <a href="/docs" className="text-sm font-medium underline-offset-4 hover:underline">
            API reference
          </a>
        </div>
      </section>

      <section aria-labelledby="instance" className="flex flex-col gap-4">
        <h2 id="instance" className="text-base font-medium">
          This instance
        </h2>
        <dl className="divide-y rounded-lg border bg-card">
          <Row label="Status">
            <span className="flex items-center gap-2">
              <span
                aria-hidden
                className={`size-2 rounded-full ${health.state === "up" ? "bg-success" : health.state === "down" ? "bg-destructive" : "bg-muted-foreground/40"}`}
              />
              {status}
            </span>
          </Row>
          <Row label="Engine">{config.engine}</Row>
          <Row label="Languages">
            <span className="font-mono text-[13px]">{config.languages.join(", ")}</span>
            <span className="text-muted-foreground"> · default {config.defaultLanguages}</span>
          </Row>
          <Row label="Accepts">PDF, JPEG and PNG</Row>
          <Row label="Limits">
            <span className="tabular-nums">
              Up to {config.maxFileMb} MB and {config.maxPages} pages per file
            </span>
          </Row>
          <Row label="Version">
            <span className="font-mono text-[13px] tabular-nums">{config.version}</span>
          </Row>
        </dl>
      </section>

      <section aria-labelledby="quickstart" className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h2 id="quickstart" className="text-base font-medium">
            Quickstart
          </h2>
          <p className="text-sm text-muted-foreground">
            Set <code className="font-mono text-[13px] text-foreground">SOMA_KEY</code> to your key, the part after the client name
            (for example after <code className="font-mono text-[13px] text-foreground">client-a:</code>).
          </p>
        </div>
        <CodeBlock label="Request" code={curlCommand(origin, config.defaultLanguages, "scan.pdf")} />
        <CodeBlock label="Response" code={RESPONSE} />
      </section>
    </div>
  );
}
