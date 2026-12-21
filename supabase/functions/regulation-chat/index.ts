// 회사 규정 챗봇: 질문 임베딩 → 비슷한 규정 검색 → Gemini가 규정만 근거로 답변
import { createClient } from "npm:@supabase/supabase-js@2";

const GEMINI_KEY = Deno.env.get("GEMINI_API_KEY") ?? "";
// 앞 모델이 과부하·지연이면 다음 모델로 다시 시도
const CHAT_MODELS = [
  Deno.env.get("GEMINI_CHAT_MODEL") ?? "gemini-flash-lite-latest",
  "gemini-3.1-flash-lite",
];
const EMBED_MODEL = "gemini-embedding-001";
const GEMINI = "https://generativelanguage.googleapis.com/v1beta/models";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });

const admin = createClient(
  Deno.env.get("SUPABASE_URL")!,
  Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
);

async function gemini(path: string, body: unknown) {
  const res = await fetch(`${GEMINI}/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  if (!res.ok) throw new Error(`Gemini ${res.status}: ${await res.text()}`);
  return res.json();
}

async function embedQuestion(text: string): Promise<number[]> {
  const r = await gemini(`${EMBED_MODEL}:embedContent`, {
    content: { parts: [{ text }] },
    taskType: "RETRIEVAL_QUERY",
    outputDimensionality: 768,
  });
  const v: number[] = r.embedding.values;
  const norm = Math.sqrt(v.reduce((s, x) => s + x * x, 0));
  return v.map((x) => x / norm);
}

type Turn = { role: "user" | "assistant"; text: string };

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ error: "POST만 지원합니다." }, 405);

  // 로그인한 사용자만 사용 가능
  const token = (req.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, "");
  const { data: auth, error: authError } = await admin.auth.getUser(token);
  if (authError || !auth?.user) return json({ error: "로그인이 필요합니다." }, 401);

  if (!GEMINI_KEY) return json({ error: "서버에 GEMINI_API_KEY가 설정되지 않았습니다." }, 500);

  let question = "";
  let history: Turn[] = [];
  try {
    const body = await req.json();
    question = String(body.question ?? "").trim();
    history = Array.isArray(body.history) ? body.history.slice(-6) : [];
  } catch {
    return json({ error: "요청 형식이 잘못되었습니다." }, 400);
  }
  if (!question) return json({ error: "질문을 입력해 주세요." }, 400);
  if (question.length > 1000) return json({ error: "질문은 1000자 이내로 입력해 주세요." }, 400);

  try {
    // 1) 질문과 비슷한 규정 찾기
    const embedding = await embedQuestion(question);
    const { data: matches, error } = await admin.rpc("match_regulations", {
      query_embedding: JSON.stringify(embedding),
      match_count: 3,
    });
    if (error) throw error;

    const context = (matches ?? [])
      .map((m: any, i: number) => `[${i + 1}] (${m.category}) ${m.title}: ${m.content}`)
      .join("\n");

    // 2) 찾은 규정만 근거로 답변
    const system =
      "당신은 회사 규정 안내 챗봇입니다. 아래 '참고 규정'에 있는 내용만 근거로 한국어로 간결하게 답하세요. " +
      "답변에 근거로 쓴 규정 제목을 함께 밝히세요. 참고 규정으로 답할 수 없는 질문이면 " +
      "'해당 내용은 등록된 규정에서 찾을 수 없습니다.'라고 답하고 추측하지 마세요.\n\n" +
      `참고 규정:\n${context || "(없음)"}`;

    const contents = [
      ...history.map((t) => ({
        role: t.role === "assistant" ? "model" : "user",
        parts: [{ text: String(t.text ?? "").slice(0, 2000) }],
      })),
      { role: "user", parts: [{ text: question }] },
    ];

    let r: any;
    for (const model of CHAT_MODELS) {
      try {
        r = await gemini(`${model}:generateContent`, {
          systemInstruction: { parts: [{ text: system }] },
          contents,
          generationConfig: { temperature: 0.2 },
        });
        break;
      } catch (e) {
        console.error(`${model} 실패:`, e);
        if (model === CHAT_MODELS.at(-1)) throw e;
      }
    }
    const answer =
      r.candidates?.[0]?.content?.parts?.map((p: any) => p.text ?? "").join("").trim() ||
      "답변을 만들지 못했습니다. 다시 질문해 주세요.";

    return json({
      answer,
      sources: (matches ?? []).map((m: any) => ({
        id: m.id,
        title: m.title,
        category: m.category,
        similarity: Math.round(m.similarity * 1000) / 1000,
      })),
    });
  } catch (e) {
    console.error(e);
    return json({ error: "답변 중 오류가 발생했습니다." }, 500);
  }
});
