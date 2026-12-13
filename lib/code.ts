import type { CodeTab } from '@/components/CodeTabs';

export const QUICK: CodeTab[] = [
  {
    id: 'py',
    label: 'Python',
    file: 'app.py',
    code: `from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8080/v1",  # ← the only change«hl»
    api_key="sk-...",
)

resp = client.chat.completions.create(
    model="auto",                      # let the router pick«hl»
    messages=[{"role": "user", "content": "Summarise this ticket"}],
)

# resp.model tells you who actually answered
# resp.usage.cost_usd tells you what it cost`,
  },
  {
    id: 'ts',
    label: 'TypeScript',
    file: 'app.ts',
    code: `import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "http://localhost:8080/v1",   // ← the only change«hl»
  apiKey: "sk-...",
});

const resp = await client.chat.completions.create({
  model: "auto",                         // let the router pick«hl»
  messages: [{ role: "user", content: "Summarise this ticket" }],
});

// resp.model tells you who actually answered`,
  },
  {
    id: 'curl',
    label: 'curl',
    file: 'shell',
    code: `curl http://localhost:8080/v1/chat/completions \\«hl»
  -H "Authorization: Bearer sk-..." \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "auto",
    "messages": [{"role": "user", "content": "Summarise this ticket"}]
  }'`,
  },
];
