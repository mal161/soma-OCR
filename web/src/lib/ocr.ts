/** What the console knows about this instance (injected by the server into index.html) and how it calls the API. */

export interface InstanceConfig {
  version: string;
  engine: string;
  languages: string[];
  defaultLanguages: string;
  maxFileMb: number;
  maxPages: number;
}

const FALLBACK: InstanceConfig = { version: "dev", engine: "tesseract", languages: ["eng"], defaultLanguages: "eng", maxFileMb: 10, maxPages: 20 };

/** Reads the JSON the server put in <script id="soma-config">; anything unusable falls back to safe defaults. */
export function parseConfig(raw: string | null | undefined): InstanceConfig {
  try {
    const v = JSON.parse(raw ?? "");
    if (!v || !Array.isArray(v.languages) || v.languages.length === 0) return FALLBACK;
    return {
      version: String(v.version ?? FALLBACK.version),
      engine: String(v.engine ?? FALLBACK.engine),
      languages: v.languages.map(String),
      defaultLanguages: String(v.defaultLanguages ?? v.languages[0]),
      maxFileMb: Number(v.maxFileMb) > 0 ? Number(v.maxFileMb) : FALLBACK.maxFileMb,
      maxPages: Number(v.maxPages) > 0 ? Number(v.maxPages) : FALLBACK.maxPages,
    };
  } catch {
    return FALLBACK;
  }
}

export interface PageOut {
  number: number;
  text: string;
  confidence: number;
}
export interface OcrResult {
  engine: string;
  languages: string;
  page_count: number;
  pages: PageOut[];
  text: string;
  confidence: number;
  duration_ms: number;
}

export type ReadOutcome =
  | { ok: true; result: OcrResult; requestId: string | null }
  | { ok: false; status: number; code: string; message: string; requestId: string | null };

const EXTENSIONS = /\.(pdf|jpe?g|png)$/i;
const TYPES = new Set(["application/pdf", "image/jpeg", "image/png"]);

/** Checks a chosen file before uploading. The service still judges the content; this only saves a round trip. */
export function checkFile(file: { name: string; size: number; type: string }, config: InstanceConfig): { code: string; message: string } | null {
  if (!TYPES.has(file.type) && !EXTENSIONS.test(file.name)) {
    return { code: "unsupported_type", message: "Choose a PDF, JPEG or PNG file." };
  }
  // A PDF is cut into parts that fit the instance's limits (see parts.ts), so only the browser's own limit applies.
  const pdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name);
  const limitMb = pdf ? Math.max(MAX_PDF_MB, config.maxFileMb) : config.maxFileMb;
  if (file.size > limitMb * 1024 * 1024) {
    return { code: "file_too_large", message: `This file is ${formatBytes(file.size)}. This page accepts ${pdf ? "PDFs" : "images"} up to ${limitMb} MB.` };
  }
  return null;
}

/** The largest PDF this page will cut into parts in the browser. */
export const MAX_PDF_MB = 100;

/** Sends one document to /v1/ocr. Never throws: network failures come back as the `network` code. */
export async function readDocument(args: {
  file: Blob;
  fileName: string;
  key: string;
  languages: string;
  signal?: AbortSignal;
  fetcher?: (url: string, init?: RequestInit) => Promise<Response>;
}): Promise<ReadOutcome> {
  const fetcher = args.fetcher ?? fetch;
  const body = new FormData();
  body.append("file", args.file, args.fileName);
  body.append("languages", args.languages);
  let res: Response;
  try {
    res = await fetcher("/v1/ocr", { method: "POST", headers: { Authorization: `Bearer ${args.key}` }, body, signal: args.signal });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      return { ok: false, status: 0, code: "cancelled", message: "Reading was cancelled.", requestId: null };
    }
    return { ok: false, status: 0, code: "network", message: "The service could not be reached.", requestId: null };
  }
  const requestId = res.headers.get("X-Request-Id");
  let json: unknown = null;
  try {
    json = await res.json();
  } catch {
    json = null;
  }
  if (res.ok && json && typeof json === "object" && "pages" in json) {
    return { ok: true, result: json as OcrResult, requestId };
  }
  const body2 = (json ?? {}) as { error?: unknown; message?: unknown };
  return {
    ok: false,
    status: res.status,
    code: typeof body2.error === "string" ? body2.error : `http_${res.status}`,
    message: typeof body2.message === "string" ? body2.message : `The service answered ${res.status}.`,
    requestId,
  };
}

/**
 * Sends one document to /v1/ocr/stream and calls `onPage` for each page the moment the service has read it.
 * Resolves with the whole result once the summary line arrives. Problems with the file come back before any page,
 * exactly as from /v1/ocr. Never throws.
 */
export async function streamDocument(args: {
  file: Blob;
  fileName: string;
  key: string;
  languages: string;
  onPage: (page: PageOut) => void;
  signal?: AbortSignal;
  fetcher?: (url: string, init?: RequestInit) => Promise<Response>;
}): Promise<ReadOutcome> {
  const fetcher = args.fetcher ?? fetch;
  const body = new FormData();
  body.append("file", args.file, args.fileName);
  body.append("languages", args.languages);
  let res: Response;
  try {
    res = await fetcher("/v1/ocr/stream", { method: "POST", headers: { Authorization: `Bearer ${args.key}` }, body, signal: args.signal });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      return { ok: false, status: 0, code: "cancelled", message: "Reading was cancelled.", requestId: null };
    }
    return { ok: false, status: 0, code: "network", message: "The service could not be reached.", requestId: null };
  }
  const requestId = res.headers.get("X-Request-Id");
  if (!res.ok || !res.body) {
    let json: { error?: unknown; message?: unknown } = {};
    try {
      json = (await res.json()) ?? {};
    } catch {
      json = {};
    }
    return {
      ok: false,
      status: res.status,
      code: typeof json.error === "string" ? json.error : `http_${res.status}`,
      message: typeof json.message === "string" ? json.message : `The service answered ${res.status}.`,
      requestId,
    };
  }

  const pages: PageOut[] = [];
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (value) buffer += value;
      // Every complete line is one JSON object; the last, partial line waits for the next chunk.
      let newline = buffer.indexOf("\n");
      while (newline >= 0) {
        const line = buffer.slice(0, newline).trim();
        buffer = buffer.slice(newline + 1);
        newline = buffer.indexOf("\n");
        if (!line) continue;
        const msg = JSON.parse(line) as { type: string } & Record<string, unknown>;
        if (msg.type === "page") {
          const page = { number: Number(msg.number), text: String(msg.text ?? ""), confidence: Number(msg.confidence) };
          pages.push(page);
          args.onPage(page);
        } else if (msg.type === "done") {
          return {
            ok: true,
            requestId,
            result: {
              engine: String(msg.engine),
              languages: String(msg.languages),
              page_count: Number(msg.page_count),
              pages,
              text: pages.map((p) => p.text).filter(Boolean).join("\n\n"),
              confidence: Number(msg.confidence),
              duration_ms: Number(msg.duration_ms),
            },
          };
        } else if (msg.type === "error") {
          return { ok: false, status: res.status, code: String(msg.error), message: String(msg.message ?? ""), requestId };
        }
      }
      if (done) break;
    }
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      return { ok: false, status: 0, code: "cancelled", message: "Reading was cancelled.", requestId };
    }
    return { ok: false, status: 0, code: "network", message: "The connection was lost while reading.", requestId };
  }
  return { ok: false, status: res.status, code: "interrupted", message: "The service stopped before the last page.", requestId };
}

const ERRORS: Record<string, { title: string; hint: string }> = {
  unauthorized: { title: "The API key was not accepted", hint: "Check the key: it is the part after the client name, e.g. after “client-a:”." },
  unsupported_type: { title: "This file type cannot be read", hint: "Send a PDF, a JPEG or a PNG." },
  file_too_large: { title: "The file is too large", hint: "Send a smaller scan, or split the PDF into parts." },
  too_many_pages: { title: "The PDF has too many pages", hint: "Split it into parts within this instance's page limit." },
  image_too_large: { title: "An image is too large to read", hint: "Scan at 300 dpi or lower and try again." },
  unreadable: { title: "The file could not be opened", hint: "It may be damaged. Export or scan it again." },
  encrypted_pdf: { title: "The PDF is protected with a password", hint: "Save a copy without a password and send that." },
  busy: { title: "All readers are busy", hint: "Try again in a few seconds." },
  unsupported_language: { title: "A language is not installed", hint: "Choose from the languages this instance lists." },
  engine_error: { title: "The OCR engine failed", hint: "Try again. If it keeps failing, quote the request id to whoever runs this instance." },
  length_required: { title: "The upload had no declared size", hint: "Upload the file again from this page." },
  bad_request: { title: "The request was incomplete", hint: "Choose a file and try again." },
  network: { title: "The service could not be reached", hint: "Check your connection, or whether this instance is running." },
  cancelled: { title: "Reading was cancelled", hint: "Choose Read text to start again." },
  interrupted: { title: "Reading stopped before the last page", hint: "The pages read so far are kept. Choose Read text to try again." },
};

/** A short title and the next step for an error code from the service (or from this page). */
export function describeError(code: string): { title: string; hint: string } {
  return ERRORS[code] ?? { title: "The request failed", hint: "Try again. If it keeps failing, quote the request id to whoever runs this instance." };
}

/**
 * A ready-to-run curl for this instance. The key stays a shell variable: the page never prints a real key.
 * `stream`: the page-by-page endpoint, with curl's buffering off (-N) so each page prints as it arrives.
 */
export function curlCommand(origin: string, languages: string, fileName: string, stream = false): string {
  return [
    `curl ${stream ? "-N " : ""}${origin}/v1/ocr${stream ? "/stream" : ""} \\`,
    `  -H "Authorization: Bearer $SOMA_KEY" \\`,
    `  -F "languages=${languages}" \\`,
    `  -F "file=@${fileName}"`,
  ].join("\n");
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}
