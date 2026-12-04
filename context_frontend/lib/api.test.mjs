import test from "node:test";
import assert from "node:assert/strict";
import {
  API_BASE_URL,
  addYouTubeSource,
  askQuestion,
  uploadSource,
} from "./api.ts";

test("ingestion calls do not install a hard timeout", async () => {
  const originalFetch = globalThis.fetch;
  const originalSetTimeout = globalThis.setTimeout;
  const delays = [];
  globalThis.fetch = async () => ({ ok: true, json: async () => ({}) });
  globalThis.setTimeout = (callback, delay) => {
    delays.push(delay);
    return originalSetTimeout(callback, 0);
  };

  try {
    await addYouTubeSource("https://youtu.be/example");
    await uploadSource(new File(["notes"], "notes.txt"));
    assert.deepEqual(delays, []);
  } finally {
    globalThis.fetch = originalFetch;
    globalThis.setTimeout = originalSetTimeout;
  }
});

test("ordinary chat calls retain the responsive timeout", async () => {
  const originalFetch = globalThis.fetch;
  const originalSetTimeout = globalThis.setTimeout;
  const delays = [];
  globalThis.fetch = async () => ({ ok: true, json: async () => ({}) });
  globalThis.setTimeout = (callback, delay) => {
    delays.push(delay);
    return originalSetTimeout(callback, 0);
  };

  try {
    await askQuestion("source", "question");
    assert.deepEqual(delays, [30000]);
  } finally {
    globalThis.fetch = originalFetch;
    globalThis.setTimeout = originalSetTimeout;
  }
});

test("chat uses the registered endpoint and request contract", async () => {
  const originalFetch = globalThis.fetch;
  const expectedResponse = { answer: "Grounded answer.", sources: [] };
  let request;
  globalThis.fetch = async (url, init) => {
    request = { url, init };
    return { ok: true, json: async () => expectedResponse };
  };

  try {
    const response = await askQuestion("pdf-source", "Summarize the document");

    assert.equal(request.url, `${API_BASE_URL}/api/chat`);
    assert.equal(request.init.method, "POST");
    assert.equal(request.init.headers["Content-Type"], "application/json");
    assert.deepEqual(JSON.parse(request.init.body), {
      source_id: "pdf-source",
      question: "Summarize the document",
    });
    assert.deepEqual(response, expectedResponse);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("production defaults to Render and trims trailing slashes", async () => {
  assert.equal(
    API_BASE_URL,
    "https://context-aware-retrieval-augmented.onrender.com"
  );
  assert.equal(API_BASE_URL.endsWith("/"), false);
});

test("all API operations target the shared configured base URL", async () => {
  const originalFetch = globalThis.fetch;
  const requestedUrls = [];
  globalThis.fetch = async (url) => {
    requestedUrls.push(String(url));
    return { ok: true, json: async () => ({ sources: [] }) };
  };

  try {
    await import("./api.ts").then(({ healthCheck, getSources }) => Promise.all([
      healthCheck(), getSources(),
    ]));
    assert.deepEqual(requestedUrls, [
      `${API_BASE_URL}/api/health`,
      `${API_BASE_URL}/api/sources`,
    ]);
    assert.ok(requestedUrls.every((url) => !/localhost|127\.0\.0\.1/.test(url)));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("local development URL can be configured as an override", async () => {
  const { spawnSync } = await import("node:child_process");
  const result = spawnSync(process.execPath, [
    "--experimental-strip-types",
    "--input-type=module",
    "-e",
    'import { API_BASE_URL } from "./lib/api.ts"; console.log(API_BASE_URL)',
  ], {
    cwd: new URL("..", import.meta.url),
    env: { ...process.env, NODE_ENV: "development", NEXT_PUBLIC_API_URL: "http://127.0.0.1:8000/" },
    encoding: "utf8",
  });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout.trim(), "http://127.0.0.1:8000");
});
