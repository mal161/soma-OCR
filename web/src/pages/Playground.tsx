import { useEffect, useRef, useState, type DragEvent } from "react";
import { AlertCircle, Check, Copy, Eye, EyeOff, FileText, Upload, X } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { CodeBlock } from "@/components/CodeBlock";
import { PaperSheet } from "@/components/PaperSheet";
import { config } from "@/lib/config";
import { checkFile, curlCommand, describeError, formatBytes, type OcrResult, type PageOut } from "@/lib/ocr";
import { readInParts, type PartInfo } from "@/lib/parts";
import { cn } from "@/lib/utils";

type Run =
  | { state: "idle" }
  | { state: "reading"; startedAt: number }
  | { state: "done"; result: OcrResult; requestId: string | null }
  | { state: "error"; code: string; message: string; requestId: string | null };

function useElapsed(since: number | null) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (since === null) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [since]);
  return since === null ? 0 : Math.max(0, Math.round((now - since) / 1000));
}

function Confidence({ value }: { value: number }) {
  const low = value < 60;
  return (
    <div className="flex items-center gap-3">
      <div className="h-1.5 w-24 overflow-hidden rounded-full bg-muted" aria-hidden>
        <div className={cn("h-full rounded-full", low ? "bg-warning" : "bg-foreground/70")} style={{ width: `${Math.max(2, value)}%` }} />
      </div>
      <span className={cn("font-mono text-xs tabular-nums", low ? "text-warning" : "text-muted-foreground")}>
        {value.toFixed(1)}% confidence
      </span>
    </div>
  );
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          window.setTimeout(() => setDone(false), 1500);
        } catch {
          setDone(false);
        }
      }}
    >
      {done ? <Check className="size-4" strokeWidth={1.5} /> : <Copy className="size-4" strokeWidth={1.5} />}
      {done ? "Copied" : label}
    </Button>
  );
}

/** Try a document against this instance. The key lives in this component's memory only. */
export function Playground() {
  const [file, setFile] = useState<File | null>(null);
  const [key, setKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [langs, setLangs] = useState<string[]>(() => config.defaultLanguages.split("+").filter((l) => config.languages.includes(l)));
  const [fieldError, setFieldError] = useState<{ field: "file" | "key" | "languages"; message: string } | null>(null);
  const [run, setRun] = useState<Run>({ state: "idle" });
  const [page, setPage] = useState(1);
  // Pages arrive one by one while reading; the sheet follows the newest until someone picks a page.
  const [livePages, setLivePages] = useState<PageOut[]>([]);
  const [follow, setFollow] = useState(true);
  // A long PDF is read in parts; this is the part being read, or null for a document sent whole.
  const [part, setPart] = useState<PartInfo | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const elapsed = useElapsed(run.state === "reading" ? run.startedAt : null);

  const choose = (f: File | undefined | null) => {
    if (!f) return;
    const problem = checkFile(f, config);
    setFile(problem ? null : f);
    setFieldError(problem ? { field: "file", message: problem.message } : null);
    if (inputRef.current) inputRef.current.value = "";
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    choose(e.dataTransfer.files?.[0]);
  };

  const submit = async () => {
    if (!file) return setFieldError({ field: "file", message: "Choose a PDF, JPEG or PNG to read." });
    if (!key.trim()) return setFieldError({ field: "key", message: "Enter your API key." });
    if (langs.length === 0) return setFieldError({ field: "languages", message: "Choose at least one language." });
    setFieldError(null);
    const controller = new AbortController();
    abortRef.current = controller;
    setRun({ state: "reading", startedAt: Date.now() });
    setLivePages([]);
    setFollow(true);
    setPage(1);
    setPart(null);
    const outcome = await readInParts({
      file,
      fileName: file.name,
      key: key.trim(),
      languages: langs.join("+"),
      // Keep each part a little under the upload limit: the form around the file adds a few bytes.
      maxPages: config.maxPages,
      maxBytes: config.maxFileMb * 1024 * 1024 - 64 * 1024,
      signal: controller.signal,
      onPage: (p) => setLivePages((prev) => [...prev, p]),
      onPart: setPart,
    });
    abortRef.current = null;
    if (outcome.ok) {
      setRun({ state: "done", result: outcome.result, requestId: outcome.requestId });
    } else {
      setRun({ state: "error", code: outcome.code, message: outcome.message, requestId: outcome.requestId });
    }
  };

  const reading = run.state === "reading";
  const result = run.state === "done" ? run.result : null;
  // While reading (or after a failure part-way) the pages read so far are shown; once done, the full result.
  const shown = result ? result.pages : livePages;
  const selected = follow && !result ? shown[shown.length - 1]?.number : page;
  const current = shown.find((p) => p.number === selected) ?? shown[0];
  const languages = langs.join("+") || config.defaultLanguages;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-8 px-4 py-10 sm:px-8 sm:py-14">
      <div className="flex flex-col gap-2">
        <p className="text-sm text-muted-foreground">Playground</p>
        <h1 className="text-2xl font-semibold">Try a document</h1>
        <p className="max-w-[62ch] text-sm leading-6 text-muted-foreground">
          Read a scan with this instance and see exactly what your integration will get back. Your key stays in this tab and is
          sent only to this service.
        </p>
      </div>

      <div className="grid items-start gap-10 lg:grid-cols-[360px_1fr]">
        <form
          className="flex flex-col gap-6"
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
          noValidate
        >
          <div className="flex flex-col gap-2">
            <Label htmlFor="file">Document</Label>
            <input
              ref={inputRef}
              id="file"
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
              className="sr-only"
              aria-describedby="file-hint"
              aria-invalid={fieldError?.field === "file"}
              onChange={(e) => choose(e.target.files?.[0])}
            />
            {file ? (
              <div className="flex items-center gap-3 rounded-lg border bg-card px-3 py-2.5">
                <FileText className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.5} />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{file.name}</p>
                  <p className="font-mono text-xs text-muted-foreground tabular-nums">{formatBytes(file.size)}</p>
                </div>
                <Button type="button" variant="ghost" size="icon-sm" aria-label="Remove file" onClick={() => setFile(null)} disabled={reading}>
                  <X className="size-4" strokeWidth={1.5} />
                </Button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => inputRef.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                className={cn(
                  "flex flex-col items-center gap-2 rounded-lg border border-dashed px-4 py-8 text-center transition-colors",
                  dragging ? "border-foreground/40 bg-accent" : "bg-card hover:bg-accent",
                )}
              >
                <Upload className="size-5 text-muted-foreground" strokeWidth={1.5} />
                <span className="text-sm font-medium">Choose a file or drop it here</span>
                <span id="file-hint" className="text-xs text-muted-foreground">
                  PDF, JPEG or PNG. Longer PDFs are read {config.maxPages} pages at a time
                </span>
              </button>
            )}
            {fieldError?.field === "file" && <p className="text-sm text-destructive">{fieldError.message}</p>}
          </div>

          <div className="flex flex-col gap-2">
            <Label htmlFor="key">API key</Label>
            <div className="relative">
              <Input
                id="key"
                type={showKey ? "text" : "password"}
                value={key}
                onChange={(e) => setKey(e.target.value)}
                autoComplete="off"
                spellCheck={false}
                className="pr-10 font-mono text-base sm:text-sm"
                aria-invalid={fieldError?.field === "key"}
                aria-describedby="key-hint"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                className="absolute top-1/2 right-1 -translate-y-1/2 text-muted-foreground"
                aria-label={showKey ? "Hide key" : "Show key"}
                onClick={() => setShowKey((v) => !v)}
              >
                {showKey ? <EyeOff className="size-4" strokeWidth={1.5} /> : <Eye className="size-4" strokeWidth={1.5} />}
              </Button>
            </div>
            <p id="key-hint" className="text-xs text-muted-foreground">
              The part after the client name, e.g. after <span className="font-mono">client-a:</span>. Not saved.
            </p>
            {fieldError?.field === "key" && <p className="text-sm text-destructive">{fieldError.message}</p>}
          </div>

          <div className="flex flex-col gap-2">
            <Label id="langs-label">Languages</Label>
            <ToggleGroup
              type="multiple"
              variant="outline"
              value={langs}
              onValueChange={setLangs}
              aria-labelledby="langs-label"
              className="flex-wrap justify-start"
            >
              {config.languages.map((l) => (
                <ToggleGroupItem
                  key={l}
                  value={l}
                  className="px-3 font-mono text-xs data-[state=on]:bg-primary data-[state=on]:text-primary-foreground"
                >
                  {l}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
            {fieldError?.field === "languages" && <p className="text-sm text-destructive">{fieldError.message}</p>}
          </div>

          <div className="flex items-center gap-3">
            <Button type="submit" className="flex-1" disabled={reading}>
              {reading ? "Reading…" : "Read text"}
            </Button>
            {reading && (
              <Button type="button" variant="outline" onClick={() => abortRef.current?.abort()}>
                Cancel
              </Button>
            )}
          </div>

          {run.state === "error" && (
            <Alert variant="destructive">
              <AlertCircle className="size-4" strokeWidth={1.5} />
              <AlertTitle>{describeError(run.code).title}</AlertTitle>
              <AlertDescription className="text-muted-foreground">
                {/* Our own next step for codes we know; the service's own words for anything new. */}
                <p className="text-foreground">{describeError(run.code).title === "The request failed" ? run.message : describeError(run.code).hint}</p>
                <p className="font-mono text-xs text-muted-foreground">
                  {run.code}
                  {run.requestId ? ` · request ${run.requestId}` : ""}
                </p>
              </AlertDescription>
            </Alert>
          )}
        </form>

        <section aria-label="Result" className="flex min-w-0 flex-col gap-6">
          <p role="status" className="sr-only">
            {reading
              ? `Reading the document, ${shown.length} page${shown.length === 1 ? "" : "s"} read so far`
              : result
                ? `Read ${result.page_count} page${result.page_count === 1 ? "" : "s"}`
                : ""}
          </p>
          {shown.length === 0 ? (
            <div className="rounded-xl border bg-card px-6 py-12 sm:px-12">
              <PaperSheet
                state={reading ? "reading" : "empty"}
                caption={
                  reading ? (
                    <span className="tabular-nums">
                      Reading {file?.name ?? "the document"}
                      {part ? ` · pages ${part.first}–${part.last}` : ""}
                      {elapsed > 0 ? ` · ${elapsed}s` : ""}
                    </span>
                  ) : (
                    "The text of your document appears here, page by page"
                  )
                }
              />
            </div>
          ) : (
            <Tabs defaultValue="text" className="gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <TabsList>
                  <TabsTrigger value="text">Text</TabsTrigger>
                  <TabsTrigger value="json" disabled={!result}>
                    JSON
                  </TabsTrigger>
                  <TabsTrigger value="curl">curl</TabsTrigger>
                </TabsList>
                <p className="font-mono text-xs text-muted-foreground tabular-nums">
                  {result
                    ? `${result.page_count} page${result.page_count === 1 ? "" : "s"} · ${(result.duration_ms / 1000).toFixed(1)}s`
                    : `${shown.length} page${shown.length === 1 ? "" : "s"} read${reading && part ? ` · part ${part.index} of ${part.total}` : ""}${reading ? ` · ${elapsed}s` : ""}`}
                  {run.state === "done" && run.requestId ? ` · ${run.requestId.slice(0, 12)}` : ""}
                </p>
              </div>

              <TabsContent value="text" className="flex flex-col gap-4">
                <div className="rounded-xl border bg-card px-6 py-10 sm:px-12">
                  <PaperSheet
                    state="text"
                    caption={
                      current ? (
                        <span className="inline-flex flex-col items-center gap-2">
                          <Confidence value={current.confidence} />
                          {reading && <span className="text-xs">Reading the next page…</span>}
                        </span>
                      ) : null
                    }
                  >
                    {current && current.text.trim() ? (
                      <p className="text-[15px] leading-7 whitespace-pre-wrap">{current.text}</p>
                    ) : (
                      <p className="text-sm text-black/60">No text was found on this page.</p>
                    )}
                  </PaperSheet>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  {shown.length > 1 ? (
                    <nav aria-label="Pages" className="flex flex-wrap gap-1">
                      {shown.map((p) => (
                        <Button
                          key={p.number}
                          type="button"
                          size="sm"
                          variant={p.number === current?.number ? "secondary" : "ghost"}
                          aria-current={p.number === current?.number ? "page" : undefined}
                          onClick={() => {
                            setFollow(false);
                            setPage(p.number);
                          }}
                          className="font-mono text-xs tabular-nums"
                        >
                          Page {p.number}
                        </Button>
                      ))}
                    </nav>
                  ) : (
                    <span />
                  )}
                  <div className="flex gap-2">
                    {current && <CopyButton text={current.text} label="Copy page" />}
                    {shown.length > 1 && (
                      <CopyButton text={shown.map((p) => p.text).filter(Boolean).join("\n\n")} label={result ? "Copy all" : "Copy pages so far"} />
                    )}
                  </div>
                </div>
              </TabsContent>

              <TabsContent value="json">{result && <CodeBlock label="Response" code={JSON.stringify(result, null, 2)} />}</TabsContent>
              <TabsContent value="curl">
                <CodeBlock label="Same request (streamed)" code={curlCommand(window.location.origin, languages, file?.name ?? "scan.pdf", true)} />
              </TabsContent>
            </Tabs>
          )}
        </section>
      </div>
    </div>
  );
}
