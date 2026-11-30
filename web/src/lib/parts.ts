import type { PDFDocument } from "pdf-lib";
import { streamDocument, type OcrResult, type PageOut, type ReadOutcome } from "./ocr";

/**
 * Long PDFs are read in parts. The service turns away a PDF over its page or size limit, so the console cuts the PDF
 * into parts that fit (up to `maxPages` pages, fewer if a part would be over `maxBytes`), reads them one after another
 * through /v1/ocr/stream, and numbers the pages straight through. Pages appear as each is read, part after part.
 */

export interface PartInfo {
  index: number; // 1-based
  total: number; // an estimate until the last part: parts can be made smaller to fit the size limit
  first: number; // 1-based page numbers in the whole document
  last: number;
}

type Fetcher = (url: string, init?: RequestInit) => Promise<Response>;

function isPdf(file: Blob, fileName: string): boolean {
  return file.type === "application/pdf" || /\.pdf$/i.test(fileName);
}

/** Opens the PDF for cutting; null when pdf-lib cannot (damaged, password-protected): such files are sent whole. */
async function openPdf(bytes: ArrayBuffer): Promise<PDFDocument | null> {
  try {
    const { PDFDocument } = await import("pdf-lib");
    const doc = await PDFDocument.load(bytes, { updateMetadata: false });
    return doc.getPageCount() > 0 ? doc : null;
  } catch {
    return null;
  }
}

async function cut(src: PDFDocument, from: number, to: number): Promise<Uint8Array> {
  const { PDFDocument } = await import("pdf-lib");
  const part = await PDFDocument.create();
  const pages = await part.copyPages(src, Array.from({ length: to - from }, (_, i) => from + i));
  for (const p of pages) part.addPage(p);
  return part.save();
}

/** The part starting at page `from` (0-based): up to `maxPages` pages, halved until it fits in `maxBytes`, never under one page. */
async function nextPart(src: PDFDocument, from: number, maxPages: number, maxBytes: number) {
  let count = Math.max(1, Math.min(maxPages, src.getPageCount() - from));
  for (;;) {
    const bytes = await cut(src, from, from + count);
    if (bytes.length <= maxBytes || count === 1) return { to: from + count, bytes };
    count = Math.max(1, Math.floor(count / 2));
  }
}

const words = (text: string) => text.split(/\s+/).filter(Boolean).length;

/**
 * Reads a document, in parts when it is a PDF over the page or size limit. Same outcome as `streamDocument`; on a
 * failure part-way, the pages already passed to `onPage` stand and the message says which pages could not be read.
 */
export async function readInParts(args: {
  file: Blob;
  fileName: string;
  key: string;
  languages: string;
  maxPages: number;
  maxBytes: number;
  onPage: (page: PageOut) => void;
  onPart?: (part: PartInfo) => void;
  signal?: AbortSignal;
  fetcher?: Fetcher;
}): Promise<ReadOutcome> {
  const whole = () => streamDocument(args);
  if (!isPdf(args.file, args.fileName)) return whole();
  const src = await openPdf(await args.file.arrayBuffer());
  if (!src) return whole();
  const pageCount = src.getPageCount();
  if (pageCount <= args.maxPages && args.file.size <= args.maxBytes) return whole();

  const stem = args.fileName.replace(/\.pdf$/i, "");
  const pages: PageOut[] = [];
  let weighted = 0;
  let wordCount = 0;
  let duration = 0;
  let last: OcrResult | null = null;
  let requestId: string | null = null;
  let from = 0;
  let index = 0;
  while (from < pageCount) {
    if (args.signal?.aborted) return { ok: false, status: 0, code: "cancelled", message: "Reading was cancelled.", requestId };
    const { to, bytes } = await nextPart(src, from, args.maxPages, args.maxBytes);
    index++;
    const info = { index, total: index + Math.ceil((pageCount - to) / args.maxPages), first: from + 1, last: to };
    args.onPart?.(info);
    const offset = from;
    const out = await streamDocument({
      ...args,
      file: new Blob([bytes as BlobPart], { type: "application/pdf" }),
      fileName: `${stem}-pages-${info.first}-${info.last}.pdf`,
      onPage: (p) => {
        const page = { ...p, number: p.number + offset };
        pages.push(page);
        args.onPage(page);
      },
    });
    if (!out.ok) {
      const where = `pages ${info.first}–${info.last}`;
      return { ...out, message: out.message ? `${out.message} (${where})` : `Could not read ${where}.` };
    }
    const partWords = words(out.result.text);
    weighted += out.result.confidence * partWords;
    wordCount += partWords;
    duration += out.result.duration_ms;
    last = out.result;
    requestId = out.requestId;
    from = to;
  }
  return {
    ok: true,
    requestId,
    result: {
      engine: last!.engine,
      languages: last!.languages,
      page_count: pageCount,
      pages,
      text: pages.map((p) => p.text).filter(Boolean).join("\n\n"),
      confidence: wordCount ? Math.round((weighted / wordCount) * 10) / 10 : 0,
      duration_ms: duration,
    },
  };
}
