# 보기: 확정 사진의 장면 프롬프트와 인물 설정

## 1. 확정 사진 S#2 카페 / 낮

`week-1/막장드라마-1화/s2-cafe-bitter-coffee-seedream-5.5.png`를 만든 프롬프트에서 앞 한 줄(LEAD)과
톤 문단을 뺀 **장면 부분**이다. 이 장면 부분만 jobs.json에 넣으면 스크립트가 앞뒤를 붙인다.
(실제로 보낸 전체 프롬프트는 같은 폴더의 `-prompt.txt`.)

잘 된 점:
- 장소·시간·날씨·창(빛이 어디서 오는지)을 첫 문단에 모았다.
- 주인공을 "a fairly tight medium close-up from the chest up, her head in the upper third"로 크게 잡았다.
  처음엔 "waist up"이라 인물이 작았고, 레퍼런스처럼 크게 잡자 배경이 크림처럼 흐려지며 톤이 맞았다.
- 표정을 "frozen: eyes slightly widened, lips slightly parted …"처럼 얼굴 부분으로 쓰고
  "subtle and natural, not exaggerated"로 눌렀다.
- 뒤 인물은 "clearly out of focus", "stone-faced and unsmiling". 1차에 "without a smile"만 썼더니 웃는 컷이 나왔다.

```json
{
  "images": [
    {
      "name": "s2-cafe-bitter-coffee",
      "size": "3:2",
      "light": "day",
      "prompt": "Scene: episode 1, scene 2. Daytime inside \"비 올 것 같은 날\", a small, quiet neighborhood café in Seoul, on a cold, overcast late-November day that looks like it might rain. White plaster walls, pale natural wood, and a large window behind her filled with bright white sky.\n\nHan Gyeoul, a Korean woman of 29, an ordinary office worker who feels the cold more than anyone, sits at a small wooden table by the window, in a fairly tight medium close-up from the chest up, her head in the upper third of the frame and slightly left of center, camera at eye level. She has long dark-brown hair worn loose in soft waves, and wears an unzipped camel-beige padded puffer jacket over an ivory turtleneck knit, with a thick cream knit scarf still wound around her neck. She holds a white ceramic cup of black americano close to her chest with both hands, having just taken the first sip. She looks off-camera to the right, toward the counter, frozen: eyes slightly widened, lips slightly parted, brows faintly drawn together, as if the bitter taste has stirred a buried memory she cannot place. The expression is subtle and natural, not exaggerated.\n\nIn the background on the right, behind the wooden counter and clearly out of focus, Kang Woobi, a tall Korean barista of 31 in a black apron over a charcoal knit, stands still and watches her, stone-faced and unsmiling. Around them, softly blurred: a matte black espresso machine, open shelves of white cups, a few small potted plants, and a small wooden sign on the back wall that reads \"비 올 것 같은 날\"."
    }
  ]
}
```

## 2. 〈쓴 커피, 차가운 크리스마스〉 인물 (같은 말을 그대로 다시 쓴다)

장면마다 머리·옷 묘사가 달라지면 다른 사람처럼 나온다. 아래 문장을 그대로 붙여 쓰고, 새 인물을 처음 만들면
여기에 덧붙인다. 대본은 `week-1/막장드라마.md`.

- **한겨울 (29)** — `Han Gyeoul, a Korean woman of 29, an ordinary office worker who feels the cold more than anyone. She has long dark-brown hair worn loose in soft waves, and wears an unzipped camel-beige padded puffer jacket over an ivory turtleneck knit, with a thick cream knit scarf wound around her neck.`
  (집 안 장면이면 겉옷만 바꾸고 머리 묘사는 그대로.)
- **강우비 (31)** — `Kang Woobi, a tall Korean barista of 31 with short dark hair, in a black apron over a charcoal knit, stone-faced and unsmiling.`
- **성탄희 (58)**, **도설아 (30)** — 아직 이 톤으로 만든 적 없음. 처음 만들 때 정한 문장을 여기에 적는다.

얼굴까지 똑같이 이어 가려면 확정 사진을 `refs`에 넣고 "the woman in image 1"로 부른다(SKILL.md 3번).

## 3. 얼굴 참조 + 밤: S#4 겨울의 원룸 / 밤 (스킬 시험)

S#2 확정 사진을 `refs`로 넣어 같은 얼굴로 밤 장면을 만든 시험이다. 얼굴과 머리는 이어졌고, 카페와 바리스타는
"leave out the café and everyone else from image 1" 덕에 따라오지 않았다. 처음 밤 톤 문단으로는 어둡고 주황빛이
돌아(밝기 40~44), 지금의 밤 톤 문단으로 고친 뒤 밝기 57~60으로 밝은 방송 스틸이 됐다.
휴대폰은 "screen facing away from the camera"로 화면 글자를 피했다.

```json
{
  "images": [
    {
      "name": "s4-gyeoul-room-night",
      "size": "3:2",
      "light": "night",
      "refs": [
        "/Users/yongmin/Downloads/afm5-examples-02/week-1/막장드라마-1화/s2-cafe-bitter-coffee-seedream-5.5.png"
      ],
      "prompt": "Scene: episode 1, scene 4. Night in Han Gyeoul's small studio apartment in Seoul in early December: a single bed with a cream duvet, a small wooden desk, a wall calendar turned to December, a string of warm fairy lights, and a window with soft out-of-focus city lights.\n\nThe young woman in image 1 is Han Gyeoul, 29; keep her face and hair exactly the same, in a new scene and pose, and leave out the café and everyone else from image 1. She wears an oversized oatmeal knit cardigan over cream pajamas, with a soft blanket over her shoulders because she is always cold. In a fairly tight medium close-up from the chest up, her head in the upper third of the frame and slightly left of center, she sits on the bed holding her phone in both hands with its screen facing away from the camera, and frowns slightly at a message she has just read, puzzled and a little unsettled, as if she has just seen a name she did not expect. The expression is subtle and natural, not exaggerated.\n\nSoftly blurred in the background: the wall calendar, the warm fairy lights, a mug on the desk, and the window."
    }
  ]
}
```

## 4. 〈겨울 녹턴〉 인물 (피아노 드라마, 2026-12-12)

- **서윤재 (32)** — `Seo Yoonjae, a Korean woman of 32, a once-celebrated concert pianist returning to the stage after a long silence. She has long straight black hair tucked behind her left ear, falling past her shoulders, and wears a simple long-sleeved black velvet concert dress with a modest boat neckline and small pearl stud earrings.`

확정 사진: `week-3/class/겨울-녹턴/s1-yoonjae-empty-stage-seedream-5.5.png` (2:3, night). 빈 공연장 무대는 1차에 "medium shot from the
waist up"으로 잡았더니 어둡고(밝기 16~31) 뒤에 피아노가 한 대 더 생겼다. "fairly tight medium close-up", "house
lights … reads light and airy", "There is only one piano on stage. No windows, no signs, no numbers" 를 넣자 밝아졌다.
빨간 객석과 검은 벨벳 때문에 채도·노란기 수치는 ✗로 나오지만 눈으로 보면 방송 스틸 톤이라 골랐다.
