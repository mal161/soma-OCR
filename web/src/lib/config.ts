import { parseConfig, type InstanceConfig } from "./ocr";

/** The instance settings the server injected into index.html (see app/console.py). */
export const config: InstanceConfig = parseConfig(document.getElementById("soma-config")?.textContent);
