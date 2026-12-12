// ── Module imports ───────────────────────────
const express = require('express');
const path = require('path');

// .env 파일이 있으면 읽는다 (Node 20.12+ 내장 기능, Vercel에서는 환경변수 사용)
try { process.loadEnvFile(path.join(__dirname, '.env')); } catch (_) { /* .env 없음 */ }

// ── App init & config ────────────────────────
const app = express();
const PORT = process.env.PORT || 3000;
const API_KEY = (process.env.OPENWEATHER_API_KEY || '').trim();
const OWM_BASE = 'https://api.openweathermap.org/data/2.5';
const CACHE_TTL_MS = 10 * 60 * 1000; // 10분: 무료 플랜 호출 횟수 아끼기

// ── In-memory data stores ────────────────────
const CITIES = [
  { id: 'seoul',     name: '서울', region: '서울특별시',     lat: 37.5665, lon: 126.9780 },
  { id: 'busan',     name: '부산', region: '부산광역시',     lat: 35.1796, lon: 129.0756 },
  { id: 'jeju',      name: '제주', region: '제주특별자치도', lat: 33.4996, lon: 126.5312 },
  { id: 'gangneung', name: '강릉', region: '강원특별자치도', lat: 37.7519, lon: 128.8761 },
  { id: 'daegu',     name: '대구', region: '대구광역시',     lat: 35.8714, lon: 128.6014 },
  { id: 'incheon',   name: '인천', region: '인천광역시',     lat: 37.4563, lon: 126.7052 },
  { id: 'gwangju',   name: '광주', region: '광주광역시',     lat: 35.1595, lon: 126.8526 },
  { id: 'daejeon',   name: '대전', region: '대전광역시',     lat: 36.3504, lon: 127.3845 },
];

const cache = new Map(); // key → { at, data }

// ── Helpers ──────────────────────────────────
const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
const WIND_DIRS = ['북', '북북동', '북동', '동북동', '동', '동남동', '남동', '남남동', '남', '남남서', '남서', '서남서', '서', '서북서', '북서', '북북서'];

async function owm(endpoint, city) {
  const url = `${OWM_BASE}/${endpoint}?lat=${city.lat}&lon=${city.lon}&units=metric&lang=kr&appid=${API_KEY}`;
  const res = await fetch(url);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body.message || `OpenWeather ${res.status}`);
    err.status = res.status === 401 ? 502 : res.status;
    throw err;
  }
  return res.json();
}

async function cached(key, loader) {
  const hit = cache.get(key);
  if (hit && Date.now() - hit.at < CACHE_TTL_MS) return hit.data;
  const data = await loader();
  cache.set(key, { at: Date.now(), data });
  return data;
}

// OpenWeather 날씨 코드 → 앱의 날씨 종류
function toCond(id) {
  if (id >= 200 && id < 600) return 'rain';   // 뇌우·이슬비·비
  if (id >= 600 && id < 700) return 'snow';
  if (id >= 700 && id < 800) return 'fog';    // 안개·연무·황사
  if (id === 800) return 'clear';
  if (id <= 802) return 'partly';
  return 'cloudy';
}
const COND_RANK = { clear: 0, partly: 1, cloudy: 2, fog: 3, rain: 4, snow: 5 };

// 도시 현지 시각 (서버가 UTC인 Vercel에서도 맞도록 timezone 오프셋 사용)
const local = (unixSec, tz) => new Date((unixSec + tz) * 1000);
const pad = (n) => String(n).padStart(2, '0');
const hhmm = (unixSec, tz) => { const d = local(unixSec, tz); return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`; };
const dateKey = (unixSec, tz) => local(unixSec, tz).toISOString().slice(0, 10);

function buildWeather(city, cur, fc, air) {
  const tz = cur.timezone;
  const nowSec = cur.dt;
  const curCond = toCond(cur.weather[0].id);
  const isNight = nowSec < cur.sys.sunrise || nowSec >= cur.sys.sunset;

  // 시간별: 지금 + 3시간 간격 8개 (24시간)
  const hourly = [
    { hour: local(nowSec, tz).getUTCHours(), temp: cur.main.temp, cond: curCond, pop: 0, isNight, isNow: true },
    ...fc.list.slice(0, 8).map((f) => ({
      hour: local(f.dt, tz).getUTCHours(),
      temp: f.main.temp,
      cond: toCond(f.weather[0].id),
      pop: Math.round((f.pop || 0) * 100),
      isNight: f.sys.pod === 'n',
    })),
  ];
  hourly[0].pop = hourly[1] ? hourly[1].pop : 0;

  // 일별: 3시간 예보를 현지 날짜로 묶기
  const todayKey = dateKey(nowSec, tz);
  const groups = new Map();
  groups.set(todayKey, { temps: [cur.main.temp], conds: [curCond], pops: [] });
  for (const f of fc.list) {
    const key = dateKey(f.dt, tz);
    if (!groups.has(key)) groups.set(key, { temps: [], conds: [], pops: [] });
    const g = groups.get(key);
    g.temps.push(f.main.temp_min, f.main.temp_max);
    g.pops.push(f.pop || 0);
    const h = local(f.dt, tz).getUTCHours();
    if (h >= 6 && h <= 21) g.conds.push(toCond(f.weather[0].id)); // 낮 시간 날씨로 대표값
  }
  const daily = [...groups.entries()]
    .filter(([, g]) => g.temps.length >= 2) // 데이터가 너무 적은 마지막 날 제외
    .slice(0, 6)
    .map(([key, g], i) => {
      const date = new Date(`${key}T00:00:00Z`);
      const conds = g.conds.length ? g.conds : [curCond];
      // 가장 자주 나온 날씨, 같으면 더 궂은 날씨
      const counts = conds.reduce((m, c) => ((m[c] = (m[c] || 0) + 1), m), {});
      const cond = Object.keys(counts).sort((a, b) => counts[b] - counts[a] || COND_RANK[b] - COND_RANK[a])[0];
      return {
        date: key,
        label: i === 0 ? '오늘' : i === 1 ? '내일' : `${WEEKDAYS[date.getUTCDay()]}요일`,
        short: i === 0 ? '오늘' : WEEKDAYS[date.getUTCDay()],
        high: Math.round(Math.max(...g.temps)),
        low: Math.round(Math.min(...g.temps)),
        cond,
        pop: Math.round(Math.max(0, ...g.pops) * 100),
      };
    });

  const sunProgress = (nowSec - cur.sys.sunrise) / (cur.sys.sunset - cur.sys.sunrise);
  const comp = air && air.list && air.list[0] ? air.list[0].components : {};

  return {
    city: { id: city.id, name: city.name, region: city.region },
    updatedAt: hhmm(nowSec, tz),
    current: {
      temp: Math.round(cur.main.temp),
      feels: Math.round(cur.main.feels_like),
      cond: curCond,
      desc: cur.weather[0].description,
      isNight,
      humidity: cur.main.humidity,
      wind: Math.round(cur.wind.speed * 10) / 10,
      windDir: WIND_DIRS[Math.round((cur.wind.deg || 0) / 22.5) % 16],
      clouds: cur.clouds ? cur.clouds.all : 0,
      pressure: cur.main.pressure,
      visibility: Math.round((cur.visibility || 0) / 100) / 10,
      pm10: comp.pm10 != null ? Math.round(comp.pm10) : null,
      pm25: comp.pm2_5 != null ? Math.round(comp.pm2_5) : null,
      sunrise: hhmm(cur.sys.sunrise, tz),
      sunset: hhmm(cur.sys.sunset, tz),
      sunProgress: Math.max(0, Math.min(1, sunProgress)),
    },
    hourly: hourly.map((h) => ({ ...h, temp: Math.round(h.temp) })),
    daily,
  };
}

function findCity(id) {
  return CITIES.find((c) => c.id === id);
}

// ── Middleware ───────────────────────────────
app.use(express.json());
app.use(express.static(path.join(__dirname)));

app.use('/api', (_req, res, next) => {
  if (!API_KEY) {
    return res.status(500).json({ success: false, message: '서버에 OPENWEATHER_API_KEY가 설정되지 않았어요.' });
  }
  next();
});

// ── API routes ───────────────────────────────
// 도시 목록 + 각 도시의 현재 기온 (지역 선택 창용)
app.get('/api/cities', async (_req, res, next) => {
  try {
    const data = await Promise.all(CITIES.map(async (city) => {
      try {
        const cur = await cached(`cur:${city.id}`, () => owm('weather', city));
        return {
          id: city.id, name: city.name, region: city.region,
          temp: Math.round(cur.main.temp),
          cond: toCond(cur.weather[0].id),
          isNight: cur.dt < cur.sys.sunrise || cur.dt >= cur.sys.sunset,
        };
      } catch (_) {
        return { id: city.id, name: city.name, region: city.region, temp: null, cond: null, isNight: false };
      }
    }));
    res.json({ success: true, data });
  } catch (err) {
    next(err);
  }
});

// 한 도시의 현재 날씨·시간별·일별 예보·대기질
app.get('/api/weather/:cityId', async (req, res, next) => {
  try {
    const city = findCity(req.params.cityId);
    if (!city) {
      return res.status(404).json({ success: false, message: '지원하지 않는 지역이에요.' });
    }
    const [cur, fc, air] = await Promise.all([
      cached(`cur:${city.id}`, () => owm('weather', city)),
      cached(`fc:${city.id}`, () => owm('forecast', city)),
      cached(`air:${city.id}`, () => owm('air_pollution', city)).catch(() => null), // 대기질은 실패해도 계속
    ]);
    res.json({ success: true, data: buildWeather(city, cur, fc, air) });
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
  console.error('[weather]', err.message);
  const status = err.status && err.status >= 400 && err.status < 600 ? err.status : 500;
  res.status(status).json({ success: false, message: '날씨 서버에서 정보를 가져오지 못했어요.' });
});

// ── Startup & export ─────────────────────────
// Local: 서버 시작 / Vercel: app export
if (require.main === module) {
  app.listen(PORT, () => console.log(`Server running on http://localhost:${PORT}`));
}
module.exports = app;
