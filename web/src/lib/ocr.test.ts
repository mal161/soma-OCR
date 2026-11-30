import { describe, expect, it } from "vitest";
import { checkFile, curlCommand, describeError, formatBytes, parseConfig, readDocument, streamDocument } from "./ocr";

const config = parseConfig(
  JSON.stringify({ version: "0.1.0", engine: "tesseract 5.5.0", languages: ["eng", "swa"], defaultLanguages: "eng", maxFileMb: 4, maxPages: 20 }),
);

describe("parseConfig", () => {
  it("reads the instance settings the server injects", () => {
    expect(config).toEqual({ version: "0.1.0", engine: "tesseract 5.5.0", languages: ["eng", "swa"], defaultLanguages: "eng", maxFileMb: 4, maxPages: 20 });
  });
  it("falls back to safe defaults when nothing was injected (dev server, or a broken page)", () => {
    const c = parseConfig("__SOMA_CONFIG__");
    expect(c.languages).toEqual(["eng"]);
    expect(c.maxFileMb).toBe(10);
  });
});

describe("checkFile", () => {
  it("accepts PDF, JPEG and PNG within the size limit", () => {
    expect(checkFile({ name: "scan.pdf", size: 1024, type: "application/pdf" }, config)).toBeNull();
    expect(checkFile({ name: "photo.JPG", size: 2048, type: "" }, config)).toBeNull();
  });
  it("refuses other types and oversize files before uploading, with the limit in the message", () => {
    expect(checkFile({ name: "notes.docx", size: 10, type: "application/vnd.openxmlformats" }, config)?.code).toBe("unsupported_type");
    const big = checkFile({ name: "photo.png", size: 5 * 1024 * 1024, type: "image/png" }, config);
    expect(big?.code).toBe("file_too_large");
    expect(big?.message).toContain("4 MB");
  });
  it("accepts a PDF over the size limit (it is read in parts), up to a limit the browser can handle", () => {
    expect(checkFile({ name: "deed.pdf", size: 30 * 1024 * 1024, type: "application/pdf" }, config)).toBeNull();
    const huge = checkFile({ name: "deed.pdf", size: 101 * 1024 * 1024, type: "application/pdf" }, config);
    expect(huge?.code).toBe("file_too_large");
    expect(huge?.message).toContain("100 MB");
  });
});

describe("describeError", () => {
  it.each(["unauthorized", "unsupported_type", "file_too_large", "too_many_pages", "image_too_large", "unreadable", "encrypted_pdf", "busy", "unsupported_language", "engine_error", "network", "interrupted"])(
    "explains %s with a next step",
    (code) => {
      const d = describeError(code);
      expect(d.title.length).toBeGreaterThan(3);
      expect(d.hint.length).toBeGreaterThan(10);
      expect(d.title).not.toMatch(/[!.]$/);
    },
  );
  it("has a sensible fallback for codes it does not know", () => {
    expect(describeError("something_new").title).toBe("The request failed");
  });
});

describe("curlCommand", () => {
  it("uses this instance's address and never contains a real key", () => {
    const cmd = curlCommand("https://soma.example.org", "eng+swa", "scan.pdf");
    expect(cmd).toContain("https://soma.example.org/v1/ocr");
    expect(cmd).toContain('-F "languages=eng+swa"');
    expect(cmd).toContain('-F "file=@scan.pdf"');
    expect(cmd).toContain("$SOMA_KEY");
  });
  it("can show the streaming request, unbuffered", () => {
    const cmd = curlCommand("https://soma.example.org", "eng", "scan.pdf", true);
    expect(cmd.split("\n")[0]).toBe("curl -N https://soma.example.org/v1/ocr/stream \\");
  });
});

describe("formatBytes", () => {
  it("formats sizes for people", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(3.4 * 1024 * 1024)).toBe("3.4 MB");
  });
});

describe("readDocument", () => {
  const file = new Blob(["%PDF-1.4"], { type: "application/pdf" });
  it("returns pages, confidence and the request id on success", async () => {
    const fetcher = async (_url: string, init?: RequestInit) => {
      expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer k1");
      return new Response(
        JSON.stringify({ engine: "tesseract 5.5.0", languages: "eng", page_count: 1, pages: [{ number: 1, text: "Receipt", confidence: 91.5 }], text: "Receipt", confidence: 91.5, duration_ms: 812 }),
        { status: 200, headers: { "X-Request-Id": "abc123" } },
      );
    };
    const r = await readDocument({ file, fileName: "a.pdf", key: "k1", languages: "eng", fetcher });
    expect(r.ok).toBe(true);
    if (r.ok) {
      expect(r.result.pages[0].text).toBe("Receipt");
      expect(r.requestId).toBe("abc123");
    }
  });
  it("returns the service's error code and message, and the request id", async () => {
    const fetcher = async () =>
      new Response(JSON.stringify({ error: "encrypted_pdf", message: "The PDF is protected with a password." }), {
        status: 422,
        headers: { "X-Request-Id": "r9" },
      });
    const r = await readDocument({ file, fileName: "a.pdf", key: "k1", languages: "eng", fetcher });
    expect(r).toEqual({ ok: false, status: 422, code: "encrypted_pdf", message: "The PDF is protected with a password.", requestId: "r9" });
  });
  it("reports a network failure without throwing", async () => {
    const fetcher = async () => {
      throw new TypeError("Failed to fetch");
    };
    const r = await readDocument({ file, fileName: "a.pdf", key: "k1", languages: "eng", fetcher });
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.code).toBe("network");
  });
});

describe("streamDocument", () => {
  const file = new Blob(["%PDF-1.4"], { type: "application/pdf" });
  const ndjson = (chunks: string[], status = 200) =>
    async () =>
      new Response(
        new ReadableStream({
          start(c) {
            for (const ch of chunks) c.enqueue(new TextEncoder().encode(ch));
            c.close();
          },
        }),
        { status, headers: { "Content-Type": "application/x-ndjson", "X-Request-Id": "s1" } },
      );

  it("hands over each page as it arrives, even when a line is split across chunks, then the whole result", async () => {
    const seen: number[] = [];
    const fetcher = ndjson([
      '{"type":"page","number":1,"text":"River","confidence":90}\n{"type":"pa',
      'ge","number":2,"text":"Lake","confidence":80}\n',
      '{"type":"done","engine":"tesseract 5.5.0","languages":"eng","page_count":2,"confidence":85,"duration_ms":900}\n',
    ]);
    const r = await streamDocument({ file, fileName: "a.pdf", key: "k", languages: "eng", fetcher, onPage: (p) => seen.push(p.number) });
    expect(seen).toEqual([1, 2]);
    expect(r.ok).toBe(true);
    if (r.ok) {
      expect(r.result.pages.map((p) => p.text)).toEqual(["River", "Lake"]);
      expect(r.result.text).toBe("River\n\nLake");
      expect(r.result.page_count).toBe(2);
      expect(r.requestId).toBe("s1");
      expect(fetcher).toBeDefined();
    }
  });

  it("keeps the pages read before a failure part-way and reports the failure", async () => {
    const seen: number[] = [];
    const r = await streamDocument({
      file,
      fileName: "a.pdf",
      key: "k",
      languages: "eng",
      fetcher: ndjson(['{"type":"page","number":1,"text":"River","confidence":90}\n{"type":"error","error":"engine_error","message":"The OCR engine failed."}\n']),
      onPage: (p) => seen.push(p.number),
    });
    expect(seen).toEqual([1]);
    expect(r).toMatchObject({ ok: false, code: "engine_error", requestId: "s1" });
  });

  it("returns problems with the file (sent before any page) like the regular endpoint", async () => {
    const fetcher = async () => new Response(JSON.stringify({ error: "unsupported_type", message: "Only PDF, JPEG and PNG files can be read." }), { status: 415 });
    const r = await streamDocument({ file, fileName: "a.txt", key: "k", languages: "eng", fetcher, onPage: () => undefined });
    expect(r).toMatchObject({ ok: false, status: 415, code: "unsupported_type" });
  });

  it("treats a stream that ends without a summary as interrupted", async () => {
    const r = await streamDocument({ file, fileName: "a.pdf", key: "k", languages: "eng", fetcher: ndjson(['{"type":"page","number":1,"text":"River","confidence":90}\n']), onPage: () => undefined });
    expect(r).toMatchObject({ ok: false, code: "interrupted" });
  });
});
