// Test-only adapter for explicitly selected Mermaid and DOM packages.
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const [modulePath, domPath, inputPath] = process.argv.slice(2);
const { JSDOM } = await import(pathToFileURL(domPath).href);
const dom = new JSDOM('<!doctype html><html><body></body></html>');
globalThis.window = dom.window;
globalThis.document = dom.window.document;
const { default: mermaid } = await import(pathToFileURL(modulePath).href);
mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', flowchart: { htmlLabels: false } });
const diagrams = JSON.parse(fs.readFileSync(inputPath, 'utf8'));
for (const diagram of diagrams) {
  try { await mermaid.parse(diagram.text); }
  catch (error) { throw new Error(`${diagram.file}:${diagram.line}: ${error.message}`); }
}
let rejected = false;
try { await mermaid.parse('flowchart TD\n  A --> ['); } catch { rejected = true; }
if (!rejected) throw new Error('Mermaid parser accepted the malformed negative control');
console.log(`Parsed ${diagrams.length} Mermaid diagrams successfully; negative control rejected`);
dom.window.close();
