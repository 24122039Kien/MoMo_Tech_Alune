// Promptfoo custom provider: talks to a running Alune API like the web app does
// (POST /api/session with a persona, then POST /api/chat with the bearer token).
// The output is the JSON of the ChatResponse, so assertions can read any field.

const BASE = process.env.ALUNE_URL ?? "http://localhost:8000";

export default class AluneProvider {
  id() {
    return "alune-chat";
  }

  async callApi(prompt, context) {
    const persona = context?.vars?.persona ?? "p_an";
    try {
      const session = await fetch(`${BASE}/api/session`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ persona_id: persona }),
      });
      if (!session.ok) return { error: `session ${session.status}` };
      const { token } = await session.json();
      const chat = await fetch(`${BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ message: prompt }),
      });
      if (!chat.ok) return { error: `chat ${chat.status}: ${await chat.text()}` };
      return { output: JSON.stringify(await chat.json()) };
    } catch (err) {
      return { error: String(err) };
    }
  }
}
