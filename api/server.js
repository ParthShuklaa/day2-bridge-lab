// Express API: React/HTML -> Express POST /api/ask -> agent POST /runs.
// Express validates input (zod), never forwards a token to the agent, and returns model, tokens and latency.
// Run:  npm start   (http://localhost:3000)
const path = require('path');
const express = require('express');
const { z } = require('zod');
require('dotenv').config({ path: path.join(__dirname, '..', '.env') });

const AGENT_URL = process.env.AGENT_URL || 'http://localhost:8001';   // CHANGE if the agent runs elsewhere
const AskBody = z.object({ question: z.string().min(3).max(2000) });

function createApp(agentUrl = AGENT_URL) {
  const app = express();
  app.use(express.json());
  app.use(express.static(path.join(__dirname, 'public')));

  app.post('/api/ask', async (req, res) => {
    const parsed = AskBody.safeParse(req.body);
    if (!parsed.success) return res.status(400).json({ error: 'question must be 3 to 2000 characters' });
    const started = Date.now();
    try {
      const r = await fetch(`${agentUrl}/runs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        // Only user_id and role go to the agent. Never the password or a JWT.
        body: JSON.stringify({ question: parsed.data.question, user_id: 'demo-user', role: 'analyst' }),
      });
      const data = await r.json();
      if (!r.ok) return res.status(r.status).json({ error: data.detail || 'Agent error' });
      console.log(`[audit] ask route=${data.route} model=${data.model} tokens=${JSON.stringify(data.tokens)}`);
      return res.json({
        answer: data.answer, label: data.label, confidence: data.confidence,
        model: data.model, route: data.route, tokens: data.tokens,
        latency_ms: Date.now() - started,       // end to end, as the user feels it
        agent_latency_ms: data.latency_ms,
      });
    } catch (err) {
      return res.status(502).json({ error: `Agent service unreachable at ${agentUrl}: ${err.message}` });
    }
  });
  return app;
}

if (require.main === module) {
  const port = process.env.PORT || 3000;
  createApp().listen(port, () => console.log(`API on http://localhost:${port}  (agent: ${AGENT_URL})`));
}

module.exports = { createApp };
