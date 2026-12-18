import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { RADICE_REPO } from "../src/esporta-json-schema.js";

function sezioneJobs(yamlTesto: string): string {
  const m = /\njobs:\n([\s\S]*)$/.exec(yamlTesto);
  return m?.[1] ?? "";
}

function bloccoJob(jobsTesto: string, nomeJob: string): string {
  const re = new RegExp(`^  ${nomeJob}:\\s*\\n([\\s\\S]*?)(?=^  [a-z0-9_-]+:|(?![\\s\\S]))`, "m");
  const m = re.exec(jobsTesto);
  return m?.[1] ?? "";
}

describe("Contratti dei workflow GitHub e Issue Template", () => {
  const dirWorkflows = path.join(RADICE_REPO, ".github", "workflows");
  const dirTemplates = path.join(RADICE_REPO, ".github", "ISSUE_TEMPLATE");

  it("mantiene esattamente i workflow attesi senza residui di test-v2 o aggiorna-dati-v2", () => {
    const files = fs
      .readdirSync(dirWorkflows)
      .filter((f) => f.endsWith(".yml") || f.endsWith(".yaml"))
      .sort();
    expect(files).toEqual(["pages.yml", "test.yml"]);
  });

  it("dichiara name e permessi minimi in ogni workflow (nessun write superfluo su repo o PR)", () => {
    for (const file of fs.readdirSync(dirWorkflows).filter((f) => f.endsWith(".yml"))) {
      const contenuto = fs.readFileSync(path.join(dirWorkflows, file), "utf8");
      expect(contenuto, `${file} senza 'name:'`).toMatch(/^name:\s+.+/m);
      expect(contenuto, `${file} senza 'permissions:'`).toMatch(/^permissions:\s*$/m);
      expect(contenuto, `${file} richiede contents: write`).not.toMatch(
        /(?:^|\n)\s*contents:\s*write\b/,
      );
      expect(contenuto, `${file} richiede pull-requests: write`).not.toMatch(
        /(?:^|\n)\s*pull-requests:\s*write\b/,
      );
    }
  });

  it("pages.yml esegue il gate prima di build/upload dist/ e deploy", () => {
    const pagesSrc = fs.readFileSync(path.join(dirWorkflows, "pages.yml"), "utf8");
    const jobs = sezioneJobs(pagesSrc);
    const gate = bloccoJob(jobs, "gate");
    const build = bloccoJob(jobs, "build");
    const deploy = bloccoJob(jobs, "deploy");

    expect(gate).toContain("npm run verifica");
    expect(build).toMatch(/needs:\s*gate\b/);
    expect(build).toMatch(/actions\/configure-pages@v\d+[\s\S]*enablement:\s*true/);
    expect(build).toContain("actions/upload-pages-artifact");
    expect(build).toMatch(/path:\s*dist\b/);
    expect(deploy).toMatch(/needs:\s*build\b/);
    expect(deploy).toContain("actions/deploy-pages");
  });

  it("test.yml esegue typecheck, esporta, build, verifica, Vitest e Playwright", () => {
    const testSrc = fs.readFileSync(path.join(dirWorkflows, "test.yml"), "utf8");
    for (const cmd of [
      "npm run typecheck",
      "npm run esporta",
      "npm run build",
      "npm run verifica",
      "npm test",
      "npm run test:e2e",
    ]) {
      expect(testSrc).toContain(cmd);
    }
  });

  it("ISSUE_TEMPLATE/config.yml e' coerente e non cita vecchi UID", () => {
    const configPath = path.join(dirTemplates, "config.yml");
    expect(fs.existsSync(configPath)).toBe(true);
    const contenuto = fs.readFileSync(configPath, "utf8");
    expect(contenuto).toContain("blank_issues_enabled:");
    expect(contenuto).not.toMatch(/\bUID\b/);
  });
});
