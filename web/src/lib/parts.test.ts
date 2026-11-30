import { describe, expect, it } from "vitest";
import { PDFDocument } from "pdf-lib";
import { readInParts } from "./parts";

/** A PDF of `pages` blank pages; `padBytes` attaches random-looking (incompressible) bytes to each page, to make parts large. */
async function makePdf(pages: number, padBytes = 0): Promise<Uint8Array> {
  const doc = await PDFDocument.create();
  for (let i = 0; i < pages; i++) {
    const page = doc.addPage([200, 200]);
    if (padBytes) {
      const noise = new Uint8Array(padBytes);
      let x = (i + 1) * 2654435761;
      for (let j = 0; j < noise.length; j++) {
        x = (x * 1103515245 + 12345) >>> 0;
        noise[j] = x >>> 24;
      }
      page.node.set(doc.context.obj("SomaNoise"), doc.context.register(doc.context.stream(noise, {})));
    }
  }
  return doc.save({ useObjectStreams: false });
}

async function pageCountOf(body: FormData): Promise<number> {
  const file = body.get("file") as Blob;
  return (await PDFDocument.load(await file.arrayBuffer())).getPageCount();
}

/** A fake /v1/ocr/stream: reads the part it was sent and streams one line per page, then the summary. */
function fakeStream(opts: { failOnCall?: number; calls?: { pages: number; name: string }[] } = {}) {
  let call = 0;
  return async (_url: string, init?: RequestInit): Promise<Response> => {
    call++;
    const body = init!.body as FormData;
    const pages = await pageCountOf(body);
    opts.calls?.push({ pages, name: (body.get("file") as File).name });
    if (call === opts.failOnCall) return Response.json({ error: "engine_error", message: "boom" }, { status: 500 });
    const lines = Array.from({ length: pages }, (_, i) => JSON.stringify({ type: "page", number: i + 1, text: `call ${call} page ${i + 1}`, confidence: 80 + call }));
    lines.push(JSON.stringify({ type: "done", engine: "tesseract 5.5.0", languages: "eng", page_count: pages, confidence: 80 + call, duration_ms: 1000 }));
    return new Response(lines.join("\n") + "\n", { status: 200, headers: { "X-Request-Id": `req-${call}` } });
  };
}

const base = { key: "k", languages: "eng", maxPages: 20, maxBytes: 4 * 1024 * 1024 };

describe("readInParts", () => {
  it("reads a 45-page PDF as parts of 20, 20 and 5, numbering the pages straight through", async () => {
    const calls: { pages: number; name: string }[] = [];
    const seen: number[] = [];
    const parts: string[] = [];
    const file = new File([await makePdf(45)], "deed.pdf", { type: "application/pdf" });
    const out = await readInParts({
      ...base,
      file,
      fileName: file.name,
      fetcher: fakeStream({ calls }),
      onPage: (p) => seen.push(p.number),
      onPart: (p) => parts.push(`${p.index}/${p.total} ${p.first}-${p.last}`),
    });
    expect(calls.map((c) => c.pages)).toEqual([20, 20, 5]);
    expect(calls[0].name).toBe("deed-pages-1-20.pdf");
    expect(parts).toEqual(["1/3 1-20", "2/3 21-40", "3/3 41-45"]);
    expect(seen).toEqual(Array.from({ length: 45 }, (_, i) => i + 1));
    expect(out.ok).toBe(true);
    if (!out.ok) return;
    expect(out.result.page_count).toBe(45);
    expect(out.result.pages[20]).toMatchObject({ number: 21, text: "call 2 page 1" });
    expect(out.result.duration_ms).toBe(3000);
    expect(out.result.confidence).toBeGreaterThan(81);
    expect(out.result.confidence).toBeLessThan(83);
    expect(out.result.text.startsWith("call 1 page 1\n\ncall 1 page 2")).toBe(true);
    expect(out.requestId).toBe("req-3");
  });

  it("sends a short PDF whole, as one request", async () => {
    const calls: { pages: number; name: string }[] = [];
    const file = new File([await makePdf(3)], "short.pdf", { type: "application/pdf" });
    const out = await readInParts({ ...base, file, fileName: file.name, fetcher: fakeStream({ calls }), onPage: () => {} });
    expect(calls).toEqual([{ pages: 3, name: "short.pdf" }]);
    expect(out.ok && out.result.page_count).toBe(3);
  });

  it("makes parts smaller when 20 pages would be over the size limit", async () => {
    const calls: { pages: number; name: string }[] = [];
    const bytes = await makePdf(8, 20_000);
    const file = new File([bytes], "heavy.pdf", { type: "application/pdf" });
    const out = await readInParts({ ...base, maxBytes: 70_000, file, fileName: file.name, fetcher: fakeStream({ calls }), onPage: () => {} });
    expect(calls.length).toBeGreaterThan(1);
    expect(calls.reduce((n, c) => n + c.pages, 0)).toBe(8);
    expect(out.ok && out.result.page_count).toBe(8);
  });

  it("stops at a part that fails, says which pages, and keeps the pages already read", async () => {
    const seen: number[] = [];
    const file = new File([await makePdf(45)], "deed.pdf", { type: "application/pdf" });
    const out = await readInParts({ ...base, file, fileName: file.name, fetcher: fakeStream({ failOnCall: 2 }), onPage: (p) => seen.push(p.number) });
    expect(seen).toHaveLength(20);
    expect(out).toMatchObject({ ok: false, code: "engine_error" });
    if (out.ok) return;
    expect(out.message).toContain("pages 21–40");
  });

  it("sends images and PDFs it cannot open unchanged", async () => {
    const calls: string[] = [];
    const fetcher = async (_u: string, init?: RequestInit) => {
      calls.push(((init!.body as FormData).get("file") as File).name);
      return Response.json({ error: "unreadable", message: "x" }, { status: 422 });
    };
    const img = new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "photo.png", { type: "image/png" });
    const broken = new File([new Uint8Array([1, 2, 3])], "broken.pdf", { type: "application/pdf" });
    await readInParts({ ...base, file: img, fileName: img.name, fetcher, onPage: () => {} });
    await readInParts({ ...base, file: broken, fileName: broken.name, fetcher, onPage: () => {} });
    expect(calls).toEqual(["photo.png", "broken.pdf"]);
  });
});
