import React from "react";
import { AbsoluteFill, Easing, interpolate, Sequence, staticFile, useCurrentFrame } from "remotion";
import { Audio } from "@remotion/media";
import { bodyFont, Bubbles, Caption, Cursor, Fish, GOLD, INK, pixelFont, SHADOW, Sprite, Wallpaper } from "./kit";

// ---------- Scene 1: hook ----------
const Taskbar: React.FC = () => (
  <div
    style={{
      position: "absolute",
      left: 0,
      right: 0,
      bottom: 0,
      height: 64,
      background: "rgba(14,22,36,0.82)",
      backdropFilter: "blur(10px)",
      borderTop: "1px solid rgba(255,255,255,0.12)",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      gap: 14,
    }}
  >
    {["#3d8bfd", "#f4b63f", "#3fbf7f", "#e2574c", "#9b6cff"].map((c, i) => (
      <div key={i} style={{ width: 38, height: 38, borderRadius: 8, background: c, opacity: 0.9 }} />
    ))}
    <div
      style={{
        position: "absolute",
        right: 28,
        color: "white",
        fontFamily: bodyFont,
        fontWeight: 600,
        fontSize: 22,
        textAlign: "right",
        lineHeight: 1.2,
      }}
    >
      10:24
      <br />
      <span style={{ fontSize: 18, opacity: 0.8 }}>19/12/2026</span>
    </div>
  </div>
);

const DesktopIcons: React.FC = () => (
  <div style={{ position: "absolute", left: 28, top: 28, display: "flex", flexDirection: "column", gap: 30 }}>
    {["Recycle Bin", "Projects", "Betta Tank"].map((n, i) => (
      <div key={n} style={{ width: 110, textAlign: "center", color: "white", fontFamily: bodyFont, fontSize: 19, textShadow: "0 1px 3px #000" }}>
        <div
          style={{
            width: 64,
            height: 56,
            margin: "0 auto 6px",
            borderRadius: 10,
            background: i === 2 ? "linear-gradient(135deg,#ff7a3d,#d9232f)" : "rgba(255,255,255,0.25)",
          }}
        />
        {n}
      </div>
    ))}
  </div>
);

export const Hook: React.FC = () => {
  const f = useCurrentFrame();
  const x = interpolate(f, [0, 135], [-260, 2150], { easing: Easing.inOut(Easing.sin) });
  const x2 = interpolate(f, [20, 135], [2200, 700]);
  return (
    <AbsoluteFill>
      <Wallpaper n={7} />
      <Bubbles count={30} seed="hook" />
      <DesktopIcons />
      <Fish src="painted/p6" x={x2} y={830 + Math.sin(f / 14) * 16} scale={1.6} facing={-1} offset={7} />
      <Fish src="painted/p1" x={x} y={660 + Math.sin(f / 12) * 22} scale={2.6} />
      <Caption text={"Your desktop is\nnow an aquarium."} at={18} y={160} size={76} align="center" />
      <Taskbar />
    </AbsoluteFill>
  );
};

// ---------- Scene 2: feed and earn ----------
const mouthAt = (t: number) => ({
  x: interpolate(t, [15, 95], [200, 1240], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.quad) }),
  y: interpolate(t, [15, 95], [720, 470], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.quad) }),
});

const PELLETS = [0, 1, 2, 3, 4].map((i) => {
  const px = 820 + i * 85;
  // find the frame at which the fish's mouth passes this pellet
  let eat = 15;
  while (mouthAt(eat).x < px && eat < 120) eat++;
  const start = 4 + i * 6;
  return { px, eat, start, endY: mouthAt(eat).y };
});

const COINS = [
  { kind: "silver", frames: 4, size: 32, x: 1150, drop: 100, pop: 140, value: 2, snd: "snd_coin_1.wav" },
  { kind: "gold", frames: 8, size: 32, x: 1300, drop: 110, pop: 152, value: 10, snd: "snd_gold.wav" },
  { kind: "diamond", frames: 8, size: 44, x: 1450, drop: 120, pop: 166, value: 100, snd: "snd_diamond.wav" },
];
const FLOOR = 880;

const Coin: React.FC<(typeof COINS)[number]> = ({ kind, frames, size, x, drop, pop }) => {
  const f = useCurrentFrame();
  if (f < drop) return null;
  const sc = 2.6;
  if (f >= pop) {
    const k = Math.floor((f - pop) / 2);
    if (k > 9) return null;
    return <Sprite file={`items/pop_${kind}_${k}.png`} x={x} y={FLOOR} w={128 * sc} h={128 * sc} />;
  }
  const y = interpolate(f, [drop, drop + 26], [480, FLOOR], { extrapolateRight: "clamp", easing: Easing.in(Easing.quad) });
  const idx = Math.floor(f / 3) % frames;
  return <Sprite file={`items/coin_${kind}_${idx}.png`} x={x} y={y} w={size * sc} h={size * sc} />;
};

const CoinCounter: React.FC = () => {
  const f = useCurrentFrame();
  let total = 1248;
  for (const c of COINS) if (f >= c.pop + 4) total += c.value;
  const bump = COINS.some((c) => f >= c.pop + 4 && f < c.pop + 12);
  return (
    <div
      style={{
        position: "absolute",
        right: 110,
        top: 110,
        display: "flex",
        alignItems: "center",
        gap: 18,
        padding: "14px 30px",
        borderRadius: 22,
        background: "rgba(8,24,48,0.6)",
        border: "2px solid rgba(255,211,92,0.5)",
        transform: `scale(${bump ? 1.12 : 1})`,
      }}
    >
      <Sprite file="items/coin_gold_0.png" x={0} y={0} w={64} h={64} style={{ position: "relative", left: 0, top: 0 }} />
      <span style={{ fontFamily: pixelFont, fontWeight: 400, fontSize: 46, color: GOLD, textShadow: SHADOW }}>
        {total.toLocaleString("en-US")}
      </span>
    </div>
  );
};

const PopLabel: React.FC<{ x: number; at: number; value: number }> = ({ x, at, value }) => {
  const f = useCurrentFrame();
  if (f < at || f > at + 30) return null;
  const t = (f - at) / 30;
  return (
    <div
      style={{
        position: "absolute",
        left: x - 100,
        width: 200,
        top: FLOOR - 120 - t * 90,
        textAlign: "center",
        fontFamily: pixelFont,
        fontWeight: 400,
        fontSize: 44,
        color: GOLD,
        opacity: 1 - t,
        textShadow: SHADOW,
      }}
    >
      +{value}
    </div>
  );
};

export const FeedEarn: React.FC = () => {
  const f = useCurrentFrame();
  const m = mouthAt(f);
  // after the meal the fish drifts on, turns back and idles
  const after = f > 95;
  const fx = after ? 1240 + Math.sin((f - 95) / 20) * 40 : m.x;
  const fy = after ? 470 + Math.sin((f - 95) / 15) * 14 : m.y;
  // cursor: comes in to feed, then clicks the coins
  const cx = interpolate(f, [0, 10, 130, 140, 146, 152, 160, 166, 190], [1500, 1000, 1000, 1150, 1150, 1300, 1300, 1450, 1450], {
    extrapolateRight: "clamp",
  });
  const cy = interpolate(f, [0, 10, 130, 140, 190], [300, 150, 150, FLOOR - 10, FLOOR - 10], { extrapolateRight: "clamp" });
  const pressed = COINS.some((c) => f >= c.pop - 2 && f < c.pop + 3) || PELLETS.some((p) => f >= p.start - 1 && f < p.start + 2);
  return (
    <AbsoluteFill>
      <Wallpaper n={8} />
      <Bubbles count={18} seed="feed" />
      {PELLETS.map((p, i) =>
        f >= p.start && f < p.eat ? (
          <Sprite
            key={i}
            file="items/pellet.png"
            x={p.px + Math.sin(f / 6 + i) * 6}
            y={interpolate(f, [p.start, p.eat], [170, p.endY])}
            w={30}
            h={30}
          />
        ) : null,
      )}
      <Fish src="painted/p1" x={fx} y={fy} scale={2.2} speed={after ? 0.5 : 0.9} />
      {COINS.map((c) => (
        <React.Fragment key={c.kind}>
          <Coin {...c} />
          <PopLabel x={c.x} at={c.pop} value={c.value} />
          <Sequence from={c.pop} durationInFrames={40} layout="none">
            <Audio src={staticFile(`items/${c.snd}`)} volume={0.7} />
          </Sequence>
        </React.Fragment>
      ))}
      <CoinCounter />
      <Caption text="Feed it." at={8} />
      <Caption text="Collect coins." at={96} y={200} color={GOLD} />
      <Cursor x={cx} y={cy} pressed={pressed} />
    </AbsoluteFill>
  );
};

// ---------- Scene 3: fifteen types ----------
const TYPES: [string, string][] = [
  ["veiltail", "Veiltail"],
  ["wild", "Wild Type"],
  ["round", "Round Tail"],
  ["plakat", "Plakat"],
  ["delta", "Delta"],
  ["halfmoon", "Halfmoon"],
  ["comb", "Comb Tail"],
  ["spade", "Spade Tail"],
  ["crowntail", "Crowntail"],
  ["halfsun", "Half-sun"],
  ["overhalfmoon", "Over-halfmoon"],
  ["double", "Double Tail"],
  ["rosetail", "Rosetail"],
  ["feathertail", "Feathertail"],
  ["dumbo", "Dumbo"],
];

export const Types: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 30%, #1f4d78 0%, #0c2340 75%)" }}>
      <Bubbles count={14} seed="types" />
      <Caption text="15 tail types to collect" at={0} y={70} size={84} align="center" font={bodyFont} />
      {TYPES.map(([dir, name], i) => {
        const col = i % 5;
        const row = Math.floor(i / 5);
        const cx = 230 + col * 365;
        const cy = 340 + row * 255;
        const appear = interpolate(f - (8 + i * 4), [0, 12], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.out(Easing.back(2)),
        });
        return (
          <div key={dir} style={{ position: "absolute", left: 0, top: 0, opacity: appear > 0 ? 1 : 0 }}>
            <div style={{ position: "absolute", left: cx, top: cy, transform: `scale(${appear})` }}>
              <Fish
                src={`types/${dir}`}
                x={90}
                y={-10}
                scale={1.15}
                offset={i * 3}
                style={{ filter: `hue-rotate(${(i * 47) % 360}deg) saturate(1.1) drop-shadow(0 8px 10px rgba(0,0,0,0.35))` }}
              />
            </div>
            <div
              style={{
                position: "absolute",
                left: cx - 170,
                width: 340,
                top: cy + 80,
                textAlign: "center",
                fontFamily: bodyFont,
                fontWeight: 800,
                fontSize: 36,
                color: INK,
                opacity: appear,
              }}
            >
              {name}
            </div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};
