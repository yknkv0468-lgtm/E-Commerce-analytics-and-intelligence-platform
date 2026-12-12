const test = require("node:test");
const assert = require("node:assert/strict");
const handler = require("../api/ask");
const period = "Full dataset";
const send = async (body, method = "POST", ip = "test") => {
  const res = {
    setHeader() {},
    status(code) {
      this.code = code;
      return this;
    },
    json(payload) {
      return { code: this.code, payload };
    },
  };
  return handler(
    {
      body,
      method,
      headers: {
        "content-type": "application/json",
        "x-vercel-forwarded-for": ip,
      },
    },
    res,
  );
};
test("Only trusted facts reach the chat, with a bounded fallback", async () => {
  process.env.GEMINI_API_KEY = "test-only";
  const query = {
    period,
    question: "How much did we sell?",
    previous: "How many buyers?",
  };
  assert.equal((await send(query, "GET")).code, 405);
  assert.equal((await send({ ...query, period: "unknown" })).code, 400);
  assert.equal((await send({ ...query, question: "x".repeat(301) })).code, 400);
  let reply = { ids: [10], insight: "Do not show 1234" };
  global.fetch = async (url, options) => {
    const context = JSON.parse(
      JSON.parse(options.body).contents[0].parts[0].text,
    );
    assert.equal(context.previous, query.previous);
    assert.equal(context.period, period);
    assert.ok(context.facts.some(([, f]) => f.includes("90 days")));
    assert.ok(context.facts.some(([, f]) => f.includes("delivery test")));
    return {
      ok: true,
      json: async () => ({
        candidates: [{ content: { parts: [{ text: JSON.stringify(reply) }] } }],
      }),
    };
  };
  const r = await send(query);
  assert.equal(r.code, 200);
  assert.match(r.payload.evidence[0], /13,221,498.11/);
  assert.equal(r.payload.insight, "");
  reply.ids = [99999];
  assert.equal((await send(query)).code, 503);
  reply.ids = [];
  assert.deepEqual((await send(query)).payload.evidence, []);
  global.fetch = async () => ({ ok: false, status: 429 });
  assert.equal((await send(query)).code, 503);
  global.fetch = async () => {
    throw Error("offline");
  };
  assert.equal((await send(query)).code, 503);
  assert.equal((await send(query)).code, 429);
  process.env.GEMINI_API_KEY = "test-only";
  global.fetch = async () => ({
    ok: true,
    json: async () => ({
      candidates: [
        {
          content: {
            parts: [
              {
                text: JSON.stringify({
                  ids: [1],
                  insight: "Check the totals.",
                }),
              },
            ],
          },
        },
      ],
    }),
  });
  assert.equal(
    (await send(query, "POST", "test2")).payload.insight,
    "Check the totals.",
  );
});
