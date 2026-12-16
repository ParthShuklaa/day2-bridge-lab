// Run from day2-bridge-sample/api:  npm test   (uses a fake agent, so Python doesn't need to be running)
const test = require('node:test');
const assert = require('node:assert');
const http = require('node:http');
const { createApp } = require('../server');

function listen(server) {
  return new Promise((resolve) => server.listen(0, () => resolve(server.address().port)));
}

test('POST /api/ask returns model, tokens and latency, and sends no token to the agent', async () => {
  let seenBody;
  const fakeAgent = http.createServer((req, res) => {
    let body = '';
    req.on('data', (c) => (body += c));
    req.on('end', () => {
      seenBody = JSON.parse(body);
      res.setHeader('Content-Type', 'application/json');
      res.end(JSON.stringify({ run_id: 'x', label: 'OK', confidence: 0.9, answer: 'Paid in 45 days.',
        model: 'mock-slm', route: 'slm', tokens: { in: 50, out: 8 }, latency_ms: 3 }));
    });
  });
  const agentPort = await listen(fakeAgent);
  const api = http.createServer(createApp(`http://localhost:${agentPort}`));
  const apiPort = await listen(api);

  const r = await fetch(`http://localhost:${apiPort}/api/ask`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question: 'When is INV-1 paid?' }),
  });
  const d = await r.json();
  assert.strictEqual(r.status, 200);
  for (const k of ['model', 'tokens', 'latency_ms', 'route']) assert.ok(k in d, `missing ${k}`);
  assert.deepStrictEqual(Object.keys(seenBody).sort(), ['question', 'role', 'user_id']);

  api.close(); fakeAgent.close();
});

test('POST /api/ask rejects a too-short question with 400', async () => {
  const api = http.createServer(createApp('http://localhost:1'));
  const port = await listen(api);
  const r = await fetch(`http://localhost:${port}/api/ask`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: 'hi' }),
  });
  assert.strictEqual(r.status, 400);
  api.close();
});

test('POST /api/ask returns 502 when the agent is down', async () => {
  const api = http.createServer(createApp('http://localhost:1'));
  const port = await listen(api);
  const r = await fetch(`http://localhost:${port}/api/ask`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: 'When is INV-1 paid?' }),
  });
  assert.strictEqual(r.status, 502);
  api.close();
});
