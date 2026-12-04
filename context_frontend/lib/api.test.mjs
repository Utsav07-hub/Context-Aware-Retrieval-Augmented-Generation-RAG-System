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
