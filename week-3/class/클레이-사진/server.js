// ── Module imports ───────────────────────────
const express = require('express');
const path = require('path');

// .env 읽기: 이 폴더부터 위로 올라가며 처음 찾은 것 (레포 루트 .env). Vercel에서는 환경변수를 씀
for (let dir = __dirname; ; dir = path.dirname(dir)) {
  try { process.loadEnvFile(path.join(dir, '.env')); break; } catch (_) { /* 없음 */ }
  if (path.dirname(dir) === dir) break;
}

// ── App init & config ────────────────────────
const app = express();
const PORT = process.env.PORT || 3000;
const FAL_KEY = (process.env.FAL_API_KEY || process.env.FAL_KEY || '').trim();
const FAL_MODEL = 'bytedance/seedream/v5.5/edit';
const FAL_QUEUE = 'https://queue.fal.run';
const MAX_IMAGE_BYTES = 6 * 1024 * 1024; // data URL 기준

// ── In-memory data stores ────────────────────
// requestId → { statusUrl, responseUrl, style, createdAt }
const jobs = new Map();

const STYLE_PROMPTS = {
  plastic:
    'glossy plasticine clay figure, smooth shiny polymer clay surface with soft specular highlights, saturated playful colors, rounded chunky simplified shapes',
  stopmotion:
    'handmade stop-motion claymation figure, matte modeling clay with subtle fingerprints and tool marks, slightly imperfect handcrafted shapes, warm miniature set lighting',
  pastel:
    'soft pastel clay figure, creamy matte air-dry clay, gentle pastel palette, puffy rounded shapes, dreamy soft diffused studio light',
};

// ── Helpers ──────────────────────────────────
function buildPrompt(style, strength) {
  const look = STYLE_PROMPTS[style];
  const amount =
    strength < 35
      ? 'Keep the face shape, hairstyle, outfit and background very close to the original photo, only turning the materials into clay.'
      : strength < 70
        ? 'Keep the person recognizable (same hairstyle, outfit colors, expression and pose), with cute slightly chibi clay proportions.'
        : 'Make it a very cute chunky clay toy version with big head, simplified features and exaggerated rounded forms, still keeping the hairstyle and outfit colors.';
  return [
    'Transform this photo into a 3D clay render.',
    `Style: ${look}.`,
    amount,
    'Same composition and framing as the photo. The background is also sculpted from clay. Cinematic 3D render, soft ambient occlusion, shallow depth of field, high detail clay texture. No text, no watermark.',
  ].join(' ');
}

// 원본 비율을 지키며 전체 픽셀을 모델 허용 범위(약 0.92~8.3MP) 안으로 맞춤
function pickSize(width, height) {
  const ratio = Math.min(Math.max(width / height || 1, 1 / 3), 3);
  const target = 1_600_000;
  const snap = (v) => Math.round(v / 16) * 16;
  return { width: snap(Math.sqrt(target * ratio)), height: snap(Math.sqrt(target / ratio)) };
}

async function fal(url, body) {
  const res = await fetch(url, {
    method: body ? 'POST' : 'GET',
    headers: { Authorization: `Key ${FAL_KEY}`, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok && res.status !== 202) {
    const detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data).slice(0, 300);
    const err = new Error(`fal ${res.status}: ${detail}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

// 서버리스에서 인스턴스가 바뀌어 jobs가 비어 있을 때를 위한 URL 재구성
function jobUrls(requestId) {
  const job = jobs.get(requestId);
  if (job) return job;
  const appPath = FAL_MODEL.split('/').slice(0, 2).join('/');
  const base = `${FAL_QUEUE}/${appPath}/requests/${requestId}`;
  return { statusUrl: `${base}/status`, responseUrl: base };
}

// ── Middleware ───────────────────────────────
app.use(express.json({ limit: '8mb' }));
app.use(express.static(path.join(__dirname)));

// ── API routes ───────────────────────────────
app.get('/api/health', (_req, res) => {
  res.json({ success: true, data: { ai: Boolean(FAL_KEY), model: FAL_MODEL } });
});

// 생성 상태 조회: 완료되면 이미지 URL을 돌려준다
app.get('/api/generate/:id', async (req, res, next) => {
  try {
    const id = req.params.id;
    if (!/^[\w-]{8,64}$/.test(id)) {
      return res.status(400).json({ success: false, message: '잘못된 요청 ID예요.' });
    }
    const { statusUrl, responseUrl } = jobUrls(id);
    const st = await fal(statusUrl);
    if (st.status !== 'COMPLETED') {
      return res.json({ success: true, data: { status: st.status, queuePosition: st.queue_position ?? null } });
    }
    const out = await fal(responseUrl);
    const image = out.images && out.images[0];
    if (!image) {
      return res.status(502).json({ success: false, message: 'AI가 이미지를 돌려주지 않았어요. 다른 사진으로 시도해 주세요.' });
    }
    jobs.delete(id);
    res.json({ success: true, data: { status: 'COMPLETED', imageUrl: image.url, width: image.width, height: image.height } });
  } catch (err) {
    next(err);
  }
});

// 생성 요청: fal 큐에 넣고 requestId를 바로 돌려준다 (서버리스 시간 제한 회피)
app.post('/api/generate', async (req, res, next) => {
  try {
    if (!FAL_KEY) {
      return res.status(503).json({ success: false, message: '서버에 FAL_API_KEY가 설정되지 않았어요.' });
    }
    const { image, style = 'plastic', strength = 60, width, height } = req.body || {};
    if (typeof image !== 'string' || !/^data:image\/(png|jpe?g|webp);base64,/.test(image)) {
      return res.status(400).json({ success: false, message: 'PNG·JPG·WEBP 사진을 보내주세요.' });
    }
    if (image.length > MAX_IMAGE_BYTES) {
      return res.status(413).json({ success: false, message: '사진이 너무 커요. 더 작은 사진을 올려주세요.' });
    }
    if (!STYLE_PROMPTS[style]) {
      return res.status(400).json({ success: false, message: '알 수 없는 스타일이에요.' });
    }
    const s = Math.min(100, Math.max(0, Number(strength) || 0));
    const prompt = buildPrompt(style, s);
    const sub = await fal(`${FAL_QUEUE}/${FAL_MODEL}`, {
      prompt,
      image_urls: [image],
      image_size: pickSize(Number(width) || 1, Number(height) || 1),
      num_images: 1,
      output_format: 'png',
      watermark: false,
    });
    jobs.set(sub.request_id, { statusUrl: sub.status_url, responseUrl: sub.response_url, style, createdAt: Date.now() });
    // 오래된 작업 정리 (30분)
    for (const [k, v] of jobs) if (Date.now() - v.createdAt > 30 * 60 * 1000) jobs.delete(k);
    res.status(202).json({ success: true, data: { requestId: sub.request_id, prompt } });
  } catch (err) {
    next(err);
  }
});

// ── SPA fallback (Express 5 문법) ─────────────
app.get('/{*splat}', (_req, res) => {
  res.sendFile(path.join(__dirname, 'index.html'));
});

// ── Error handler ────────────────────────────
app.use((err, _req, res, _next) => {
  console.error(err.message);
  if (err.type === 'entity.too.large') {
    return res.status(413).json({ success: false, message: '사진이 너무 커요. 더 작은 사진을 올려주세요.' });
  }
  const status = err.status === 401 || err.status === 403 ? 502 : err.status === 422 ? 400 : 500;
  const message =
    err.status === 401 || err.status === 403 ? 'AI 서버 인증에 실패했어요. API 키를 확인해 주세요.'
      : err.status === 422 ? 'AI가 이 사진을 처리하지 못했어요. 다른 사진으로 시도해 주세요.'
        : 'AI 생성 중 문제가 생겼어요. 잠시 후 다시 시도해 주세요.';
  res.status(status).json({ success: false, message });
});

// ── Startup & export ─────────────────────────
if (require.main === module) {
  app.listen(PORT, () => console.log(`클레이미 서버: http://localhost:${PORT}  (AI ${FAL_KEY ? '켜짐' : '꺼짐 — FAL_API_KEY 없음'})`));
}
module.exports = app;
