import React from "react";
import {
  AbsoluteFill,
  Composition,
  Easing,
  interpolate,
  random,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Audio } from "@remotion/media";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { bodyFont, FLARE, Bubbles, Cursor, Fish, GOLD, INK, pixelFont, SHADOW, Sprite, Wallpaper } from "./kit";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.quad);

// Layout helper: everything is placed relative to the frame so one scene serves 16:9 and 9:16.
const useLayout = () => {
  const { width: W, height: H } = useVideoConfig();
  const V = H > W;
  return { W, H, V, cx: W / 2, swimY: V ? H * 0.54 : H * 0.56, k: V ? 1.25 : 1, floor: V ? H * 0.8 : H * 0.84, capY: V ? 230 : 70 };
};

// ---------- shared pieces ----------
const Title: React.FC<{ text: string; at?: number; y?: number; color?: string; size?: number; font?: string }> = ({
  text,
  at = 0,
  y,
  color = INK,
  size,
  font = pixelFont,
}) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const L = useLayout();
  const p = spring({ frame: f - at, fps, config: { damping: 14, mass: 0.7 } });
  return (
    <div
      style={{
        position: "absolute",
        left: 70,
        right: 70,
        top: y ?? L.capY,
        textAlign: "center",
        fontFamily: font,
        fontSize: size ?? (L.V ? 54 : 56),
        lineHeight: 1.4,
        color,
        textShadow: SHADOW,
        fontWeight: font === pixelFont ? 400 : 800,
        fontVariantLigatures: "none",
        whiteSpace: "pre-line",
        opacity: p,
        transform: `translateY(${interpolate(p, [0, 1], [30, 0])}px)`,
      }}
    >
      {text}
    </div>
  );
};

const Taskbar: React.FC = () => {
  const L = useLayout();
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        height: 64,
        background: "rgba(14,22,36,0.85)",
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
      {!L.V && (
        <div style={{ position: "absolute", right: 28, color: "white", fontFamily: "Segoe UI", fontSize: 22 }}>10:24</div>
      )}
    </div>
  );
};

const Desktop: React.FC<{ n?: number; children: React.ReactNode }> = ({ n = 7, children }) => {
  const L = useLayout();
  return (
    <AbsoluteFill>
      <Wallpaper n={n} zoom={[1.02, 1.06]} />
      <Bubbles count={L.V ? 22 : 26} seed={`d${n}`} area={[0, 0, L.W, L.H]} />
      {children}
      <Taskbar />
    </AbsoluteFill>
  );
};

// The game's own speech bubble: cream box, dark plum outline, Segoe UI bold, optional "% full" bar.
const SpeechBubble: React.FC<{ x: number; y: number; lines: string[]; bar?: number; at: number; until?: number }> = ({
  x,
  y,
  lines,
  bar,
  at,
  until = 9999,
}) => {
  const f = useCurrentFrame();
  if (f < at || f >= until) return null;
  const k = 2; // the game's 10pt bubble, doubled for video
  const fill = bar === undefined ? "" : bar > 0.5 ? "#5cc46a" : bar > 0.2 ? "#e8c040" : "#d8504a";
  const pop = interpolate(f - at, [0, 6], [0.6, 1], { ...clamp, easing: Easing.out(Easing.back(2)) });
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        transform: `translate(-50%, -100%) scale(${pop})`,
        transformOrigin: "50% 100%",
        background: "#fff8e6",
        border: `${2 * k}px solid #2a1a36`,
        padding: `${5 * k}px ${10 * k}px`,
        fontFamily: "Segoe UI",
        fontWeight: 700,
        fontSize: 14 * k,
        color: "#2a1a36",
        textAlign: "center",
        whiteSpace: "nowrap",
        lineHeight: 1.35,
      }}
    >
      {lines.map((l) => (
        <div key={l}>{l}</div>
      ))}
      {bar !== undefined && (
        <div
          style={{
            position: "relative",
            width: 150 * k,
            height: 16 * k,
            margin: `${6 * k}px auto ${3 * k}px`,
            background: "#e8dcc4",
            border: "2px solid #2a1a36",
          }}
        >
          <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: `${bar * 100}%`, background: fill }} />
          <div style={{ position: "absolute", inset: 0, fontSize: 11 * k, lineHeight: `${14 * k}px` }}>{Math.round(bar * 100)}% full</div>
        </div>
      )}
    </div>
  );
};

// Classic Windows popup menu, like the game's tkinter menus.
type Item = { label: string; disabled?: boolean; sep?: boolean; arrow?: boolean; hot?: boolean };
const Menu: React.FC<{ x: number; y: number; items: Item[]; scale: number; width?: number }> = ({ x, y, items, scale, width = 360 }) => (
  <div
    style={{
      position: "absolute",
      left: x,
      top: y,
      width,
      transform: `scale(${scale})`,
      transformOrigin: "0 0",
      background: "#f2f2f2",
      border: "1px solid #a0a0a0",
      boxShadow: "3px 3px 8px rgba(0,0,0,0.35)",
      padding: "3px 0",
      fontFamily: "Segoe UI",
      fontSize: 15,
      color: "#111",
    }}
  >
    {items.map((it, i) =>
      it.sep ? (
        <div key={i} style={{ height: 1, background: "#cfcfcf", margin: "4px 2px" }} />
      ) : (
        <div
          key={i}
          style={{
            padding: "3px 22px",
            display: "flex",
            justifyContent: "space-between",
            color: it.disabled ? "#6d6d6d" : it.hot ? "white" : "#111",
            background: it.hot ? "#0078d7" : "transparent",
          }}
        >
          <span>{it.label}</span>
          {it.arrow && <span>▸</span>}
        </div>
      ),
    )}
  </div>
);

const KeyChip: React.FC<{ keys: string[]; at: number; y: number }> = ({ keys, at, y }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: f - at, fps, config: { damping: 11 } });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: y, display: "flex", justifyContent: "center", gap: 16, transform: `scale(${p})` }}>
      {keys.map((k, i) => (
        <React.Fragment key={k}>
          {i > 0 && <span style={{ color: INK, fontFamily: bodyFont, fontWeight: 800, fontSize: 48, textShadow: SHADOW }}>+</span>}
          <span
            style={{
              padding: "8px 26px",
              borderRadius: 14,
              background: "#f6f2ea",
              borderBottom: "7px solid #b8ad98",
              fontFamily: "Segoe UI",
              fontWeight: 700,
              fontSize: 44,
              color: "#2a1a36",
            }}
          >
            {k}
          </span>
        </React.Fragment>
      ))}
    </div>
  );
};

const FeederCursor: React.FC<{ x: number; y: number; shake: boolean }> = ({ x, y, shake }) => (
  <Sprite file="items/feeder.png" x={x + 32} y={y - 32} w={96} h={96} style={{ transform: `rotate(${shake ? -18 : 0}deg)` }} />
);

const Popper: React.FC<{ kind: string; x: number; y: number; at: number }> = ({ kind, x, y, at }) => {
  const f = useCurrentFrame();
  const k = Math.floor((f - at) / 2);
  if (f < at || k > 9) return null;
  return <Sprite file={`items/pop_${kind}_${k}.png`} x={x} y={y} w={300} h={300} />;
};

const PlusLabel: React.FC<{ x: number; y: number; at: number; text: string }> = ({ x, y, at, text }) => {
  const f = useCurrentFrame();
  if (f < at || f > at + 28) return null;
  const t = (f - at) / 28;
  return (
    <div
      style={{
        position: "absolute",
        left: x - 150,
        width: 300,
        top: y - 110 - t * 80,
        textAlign: "center",
        fontFamily: pixelFont,
        fontSize: 44,
        color: GOLD,
        opacity: 1 - t,
        textShadow: SHADOW,
      }}
    >
      {text}
    </div>
  );
};

// ---------- A: it lives on your desktop ----------
const Notepad: React.FC = () => {
  const L = useLayout();
  const w = L.V ? 900 : 980;
  const h = L.V ? 640 : 560;
  return (
    <div
      style={{
        position: "absolute",
        left: (L.W - w) / 2 - (L.V ? 0 : 220),
        top: L.V ? L.H * 0.36 : 230,
        width: w,
        height: h,
        background: "white",
        borderRadius: 10,
        overflow: "hidden",
        boxShadow: "0 20px 50px rgba(0,0,0,0.45)",
        fontFamily: "Segoe UI",
      }}
    >
      <div style={{ height: 46, background: "#eef1f6", display: "flex", alignItems: "center", padding: "0 18px", fontSize: 20, color: "#333" }}>
        notes.txt - Notepad
        <span style={{ marginLeft: "auto", letterSpacing: 26, color: "#555" }}>–▢✕</span>
      </div>
      <div style={{ padding: 26, fontFamily: "Consolas, monospace", fontSize: 26, color: "#222", lineHeight: 1.6 }}>
        to do:
        <br />- reply to emails
        <br />- finish the report
        <br />- feed the fish
      </div>
    </div>
  );
};

const SceneDesktop: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const x = interpolate(f, [0, 100], [-200, L.W + 260], { easing: ease });
  return (
    <Desktop>
      <Notepad />
      <Fish src="painted/p1" x={x} y={(L.V ? L.H * 0.55 : L.H * 0.55) + Math.sin(f / 10) * 16} scale={L.V ? 2.1 : 2.3} speed={0.8} />
      <Title text={L.V ? "A betta fish\nthat lives on\nyour desktop" : "A betta fish that lives\non your desktop"} at={4} />
    </Desktop>
  );
};

// ---------- B: click it, it's hungry ----------
const SceneHungry: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const fx = L.cx + 90 + Math.sin(f / 18) * 20;
  const fy = L.swimY + 80 + Math.sin(f / 12) * 8;
  const cx = interpolate(f, [0, 14], [L.W * 0.85, fx - 160], { ...clamp, easing: ease });
  const cy = interpolate(f, [0, 14], [L.H * 0.9, fy], { ...clamp, easing: ease });
  return (
    <Desktop n={8}>
      <Fish src="painted/p6" x={fx} y={fy} scale={2.1 * L.k} speed={0.35} />
      <SpeechBubble
        x={fx - 180}
        y={fy - 150}
        at={18}
        lines={["Mochi ♂: Hungry", "Juvenile, 32/50 pellets, curious"]}
        bar={interpolate(f, [18, 40], [0.35, 0.12], clamp)}
      />
      <Cursor x={cx} y={cy} pressed={f >= 15 && f < 19} />
      <Title text="It gets hungry..." at={2} />
    </Desktop>
  );
};

// ---------- C: feed it with a hotkey ----------
const SceneFeed: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const spread = L.V ? 230 : 300;
  const clicks = [34, 44, 54].map((t, i) => ({ t, x: L.cx + (i - 1) * spread }));
  const path = (t: number) => ({
    x: interpolate(t, [45, 105], [L.cx - spread - 380, L.cx + spread + 120], { ...clamp, easing: ease }),
    y: L.swimY + 60,
  });
  const pellets = clicks.map((c) => {
    let eat = 45;
    while (path(eat).x < c.x && eat < 130) eat++;
    return { ...c, eat };
  });
  const cursorX = interpolate(f, [20, 34, 44, 54, 70], [L.W * 0.8, clicks[0].x, clicks[1].x, clicks[2].x, L.W * 0.82], clamp);
  const cursorY = interpolate(f, [20, 34, 70], [L.H * 0.45, L.swimY - 260, L.swimY - 300], clamp);
  const m = path(f);
  const full = interpolate(f, pellets.map((p) => p.eat).concat([200]), [0.45, 0.75, 1, 1], clamp);
  const feederOn = f >= 18 && f < 120;
  return (
    <Desktop n={8}>
      {pellets.map((p, i) =>
        f >= p.t && f < p.eat ? (
          <Sprite key={i} file="items/pellet.png" x={p.x + Math.sin(f / 5 + i) * 5} y={interpolate(f, [p.t, p.eat], [L.swimY - 250, m.y], clamp)} w={30} h={30} />
        ) : null,
      )}
      <Fish src="painted/p6" x={m.x} y={m.y + Math.sin(f / 10) * 6} scale={2.1 * L.k} speed={0.9} />
      <SpeechBubble x={L.cx} y={m.y - 170} at={112} lines={["Mochi ♂: Full"]} bar={full} />
      {feederOn ? (
        <FeederCursor x={cursorX} y={cursorY} shake={clicks.some((c) => f >= c.t - 2 && f < c.t + 3)} />
      ) : f < 18 ? null : (
        <Cursor x={cursorX} y={cursorY} />
      )}
      <KeyChip keys={["Ctrl", "Alt", "F"]} at={4} y={L.capY + (L.V ? 120 : 110)} />
      <Title text="...so you feed it" at={0} />
    </Desktop>
  );
};

// ---------- D: coins ----------
const SceneCoins: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const fx = L.cx + 60 + Math.sin(f / 16) * 30;
  const fy = L.swimY + Math.sin(f / 11) * 10;
  const coins = [
    { kind: "silver", n: 4, size: 32, drop: 2, x: L.cx - (L.V ? 300 : 420), pop: -1, value: 2, snd: "" },
    { kind: "gold", n: 8, size: 32, drop: 12, x: L.cx + 40, pop: 44, value: 10, snd: "snd_gold.wav" },
    { kind: "diamond", n: 8, size: 44, drop: 40, x: L.cx + (L.V ? 300 : 360), pop: 78, value: 100, snd: "snd_diamond.wav" },
  ];
  const snailX = interpolate(f, [0, 110], [L.cx - (L.V ? 620 : 900), L.cx - (L.V ? 150 : 250)]);
  const snailGot = snailX + 70 > coins[0].x;
  const counter = 1248 + (f >= 47 ? 10 : 0) + (f >= 81 ? 100 : 0) + (snailGot ? 2 : 0);
  const cursorX = interpolate(f, [20, 42, 60, 76], [L.W * 0.9, coins[1].x, coins[1].x + 80, coins[2].x], clamp);
  const cursorY = interpolate(f, [20, 42, 60, 76], [L.H * 0.4, L.floor - 10, L.floor - 40, L.floor - 10], clamp);
  return (
    <Desktop n={7}>
      <Fish src="painted/p1" x={fx} y={fy} scale={2 * L.k} speed={0.4} />
      {coins.map((c) => {
        if (f < c.drop) return null;
        const gone = c.pop >= 0 ? f >= c.pop : snailGot;
        const y = interpolate(f, [c.drop, c.drop + 26], [fy + 40, L.floor], { ...clamp, easing: Easing.in(Easing.quad) });
        return (
          <React.Fragment key={c.kind}>
            {!gone && <Sprite file={`items/coin_${c.kind}_${Math.floor(f / 3) % c.n}.png`} x={c.x} y={y} w={c.size * 2.6} h={c.size * 2.6} />}
            {c.pop >= 0 && (
              <>
                <Popper kind={c.kind} x={c.x} y={L.floor} at={c.pop} />
                <PlusLabel x={c.x} y={L.floor} at={c.pop} text={`+${c.value}`} />
                <Sequence from={c.pop} durationInFrames={40} layout="none">
                  <Audio src={staticFile(`items/${c.snd}`)} volume={0.7} />
                </Sequence>
              </>
            )}
          </React.Fragment>
        );
      })}
      <Sprite file={`helpers/snail/swim_${Math.floor(f / 2) % 16}.png`} x={snailX} y={L.floor + 8} w={76 * 2.4} h={40 * 2.4} />
      <div
        style={{
          position: "absolute",
          right: L.V ? undefined : 90,
          left: L.V ? 0 : undefined,
          width: L.V ? "100%" : undefined,
          top: L.V ? L.capY + 190 : 160,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 16, padding: "12px 28px", borderRadius: 20, background: "rgba(8,24,48,0.65)" }}>
          <Sprite file="items/coin_gold_0.png" x={0} y={0} w={56} h={56} style={{ position: "relative", left: 0, top: 0 }} />
          <span style={{ fontFamily: pixelFont, fontSize: 40, color: GOLD, textShadow: SHADOW }}>{counter.toLocaleString("en-US")}</span>
        </div>
      </div>
      <Cursor x={cursorX} y={cursorY} pressed={f >= 42 && f < 46 || (f >= 76 && f < 80)} />
      <Title text={L.V ? "Happy fish\ndrop coins" : "Happy fish drop coins"} at={0} y={L.V ? L.capY : undefined} />
    </Desktop>
  );
};

// ---------- E: grow ----------
const SceneGrow: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const stage = f < 26 ? 0 : f < 52 ? 1 : 2;
  const names = ["Baby", "Juvenile", "Adult"];
  const y = L.swimY + 40 + Math.sin(f / 10) * 8;
  const beat = [0, 26, 52][stage];
  const pop = interpolate(f - beat, [0, 8], [0.7, 1], { ...clamp, easing: Easing.out(Easing.back(3)) });
  const scale = [2.6, 1.5, 2.3][stage] * pop * L.k;
  return (
    <Desktop n={4}>
      {stage === 0 ? (
        <Fish src="painted/p14" prefix="baby_" x={L.cx + 120} y={y} scale={scale} speed={0.6} />
      ) : (
        <Fish src="painted/p14" x={L.cx + 180 * (scale / 2.3)} y={y} scale={scale} speed={0.5} />
      )}
      {stage > 0 && <Popper kind="gold" x={L.cx} y={y} at={beat} />}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: L.swimY + (L.V ? 260 : 210),
          display: "flex",
          justifyContent: "center",
          gap: 18,
          fontFamily: bodyFont,
          fontWeight: 800,
          fontSize: L.V ? 40 : 42,
        }}
      >
        {names.map((n, i) => (
          <span
            key={n}
            style={{
              padding: "8px 24px",
              borderRadius: 40,
              background: i === stage ? GOLD : "rgba(8,24,48,0.6)",
              color: i === stage ? "#3a2400" : INK,
            }}
          >
            {n}
          </span>
        ))}
      </div>
      <Title text="Watch it grow up" at={0} />
    </Desktop>
  );
};

// ---------- F: right-click, shop, a new fish drops in ----------
const SceneShop: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const ms = L.V ? 1.62 : 1.7;
  const mw = L.V ? 340 : 360;
  const sw = L.V ? 300 : 330;
  const mx = L.V ? 16 : L.cx - 560;
  const my = L.V ? L.H * 0.3 : 200;
  const shopRow = 11; // index of "Shop" in the list below
  const rowH = 25.5 * ms;
  const menuOpen = f >= 8 && f < 48;
  const subOpen = f >= 24 && f < 48;
  const shopY = my + (3 + (shopRow - 1) * 25.5 + 9 + 12.75) * ms;
  const subX = mx + mw * ms - 6;
  const fishItemY = shopY - 4 * ms - 12.75 * ms + 3 * ms + rowH * 1.5;
  const cx = interpolate(f, [0, 6, 22, 30, 40], [L.W * 0.8, mx, mx + 120 * ms, subX + 60 * ms, subX + 60 * ms], { ...clamp, easing: ease });
  const cy = interpolate(f, [0, 6, 22, 30, 40], [L.H * 0.9, my, shopY, shopY, fishItemY], { ...clamp, easing: ease });
  const items: Item[] = [
    { label: "Mochi ♂  -  Male, full", disabled: true },
    { label: "Halfmoon  -  adult", disabled: true },
    { label: "Personality: Curious", disabled: true },
    { label: "1,360 coins", disabled: true },
    { sep: true, label: "" },
    { label: "Feeder  (Ctrl+Alt+F)" },
    { label: "Rename..." },
    { label: "Breed with...", arrow: true },
    { label: "My fish...  (2/5 swimming)" },
    { label: "Fish show..." },
    { label: "Collection book...  (9/165)" },
    { label: "Shop", arrow: true, hot: subOpen },
    { label: "Take a photo" },
  ];
  const sub: Item[] = [
    { label: "Today's fish...  (3 for sale)" },
    { label: "Fish...", hot: f >= 40 },
    { label: "Food", arrow: true },
    { label: "Bigger tank  -  300 coins" },
    { label: "Decorations..." },
  ];
  // the new fish drops from the top in a splash of bubbles; the others turn to look
  const drop = interpolate(f, [52, 80], [-200, L.swimY - 40], { ...clamp, easing: Easing.out(Easing.cubic) });
  const looking = f > 60;
  const ax = L.cx - (L.V ? 300 : 520) + (looking ? interpolate(f, [60, 100], [0, 120], clamp) : Math.sin(f / 14) * 20);
  const bx = L.cx + (L.V ? 340 : 560) - (looking ? interpolate(f, [60, 100], [0, 120], clamp) : 0);
  return (
    <Desktop n={3}>
      <Fish src="painted/p1" x={ax} y={L.swimY + 230} scale={1.7} facing={1} speed={0.5} />
      <Fish src="painted/p6" x={bx} y={L.swimY + 300} scale={1.7} facing={looking ? -1 : 1} offset={5} speed={0.5} />
      {f >= 52 && (
        <>
          <Fish src="painted/p2" x={L.cx + 170} y={drop} scale={2} speed={0.7} />
          {new Array(16).fill(0).map((_, i) => {
            const t = f - 70 - random(`sp${i}`) * 6;
            if (t < 0 || t > 30) return null;
            const ang = random(`sa${i}`) * Math.PI * 2;
            return (
              <Sprite
                key={i}
                file={`items/bubble_${i % 3}.png`}
                x={L.cx + Math.cos(ang) * t * 9}
                y={L.swimY - 40 + Math.sin(ang) * t * 6 - t * 3}
                w={36}
                h={36}
                style={{ opacity: 1 - t / 30 }}
              />
            );
          })}
        </>
      )}
      {menuOpen && <Menu x={mx} y={my} items={items} scale={ms} width={mw} />}
      {subOpen && <Menu x={subX} y={shopY - 12.75 * ms - 4 * ms} items={sub} scale={ms} width={sw} />}
      <Cursor x={cx} y={cy} pressed={(f >= 4 && f < 8) || (f >= 43 && f < 47)} />
      <Title text={f < 50 ? "Right-click for the shop" : "No two fish look alike"} at={f < 50 ? 0 : 50} />
    </Desktop>
  );
};

// ---------- G: face-off ----------
const SceneTemper: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const gap = L.V ? 0 : 0;
  const meet = 22;
  const ax = f < 52 ? interpolate(f, [0, meet], [L.cx - 700, L.cx - 20 - gap], { ...clamp, easing: Easing.out(Easing.quad) }) : interpolate(f, [52, 95], [L.cx - 20, L.W + 300], { easing: Easing.in(Easing.quad) });
  const bx = f < 52 ? interpolate(f, [0, meet], [L.cx + 700, L.cx + 20 + gap], { ...clamp, easing: Easing.out(Easing.quad) }) : interpolate(f, [52, 90], [L.cx + 20, L.W + 500], { easing: Easing.in(Easing.quad) });
  const flaring = f >= meet && f < 52;
  const shake = flaring ? Math.sin(f * 2.2) * 6 : 0;
  const y = L.swimY + 60;
  return (
    <Desktop n={5}>
      <Fish src="painted/p13" x={ax + shake} y={y} scale={2 * L.k} facing={1} flare={flaring ? FLARE["painted/p13"] : undefined} speed={0.9} />
      <Fish src="painted/p9" x={bx - shake} y={y + 6} scale={2 * L.k} facing={f < 52 ? -1 : 1} flare={flaring ? FLARE["painted/p9"] : undefined} offset={4} speed={0.9} />
      <Title text="Every fish has a personality" at={0} />
      <Title text="...and a temper" at={30} y={L.capY + (L.V ? 170 : 90)} color={GOLD} size={L.V ? 46 : 46} />
    </Desktop>
  );
};

// ---------- H: breed, eggs hatch ----------
const SceneBreed: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  const nestY = L.V ? L.H * 0.42 : 400;
  const a = f * 0.07;
  const rx = L.V ? 300 : 380;
  const pos = (ang: number) => ({ x: L.cx + Math.cos(ang) * rx, y: nestY + 230 + Math.sin(ang) * 70 });
  const face = (ang: number): 1 | -1 => (-Math.sin(ang) >= 0 ? 1 : -1);
  const nestN = Math.floor(interpolate(f, [0, 30], [12, 46], clamp));
  const eggs = f >= 40 && f < 100;
  const later = f >= 86 && f < 102;
  const hatch = f >= 100;
  return (
    <Desktop n={4}>
      {new Array(nestN).fill(0).map((_, i) => {
        const an = random(`na${i}`) * Math.PI;
        const r = random(`nr${i}`);
        const s = i % 3;
        return (
          <Sprite key={i} file={`items/bubble_${s}.png`} x={L.cx + Math.cos(an) * 260 * r} y={nestY - 40 + Math.sin(an) * 36 * r} w={[24, 36, 48][s]} h={[24, 36, 48][s]} />
        );
      })}
      {eggs &&
        new Array(8).fill(0).map((_, i) => (
          <div
            key={i}
            style={{
              position: "absolute",
              left: L.cx - 90 + i * 22,
              top: nestY + (i % 3) * 7,
              width: 18,
              height: 18,
              borderRadius: 9,
              background: f > 80 ? "radial-gradient(circle at 50% 55%, #222 0 3px, #f7efe0 4px)" : "radial-gradient(circle at 35% 35%, #fffaf0, #e2d4b8)",
            }}
          />
        ))}
      {f < 70 && (
        <>
          <Fish src="painted/p13" {...pos(a)} scale={1.5 * L.k} facing={face(a)} />
          <Fish src="painted/p5" {...pos(a + Math.PI)} scale={1.5 * L.k} facing={face(a + Math.PI)} offset={5} />
        </>
      )}
      <SpeechBubble x={L.cx} y={nestY - 90} at={56} until={86} lines={["Eggs: hatching in 9:58"]} />
      {later && (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: nestY + 120,
            textAlign: "center",
            fontFamily: pixelFont,
            fontSize: 40,
            color: INK,
            textShadow: SHADOW,
          }}
        >
          10 minutes later...
        </div>
      )}
      {hatch &&
        ["painted/p12", "painted/p7", "painted/p3"].map((src, i) => {
          const t = interpolate(f, [100 + i * 4, 135], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
          return (
            <Fish
              key={src}
              src={src}
              prefix="baby_"
              x={L.cx + (i - 1) * (L.V ? 280 : 340) * t + 60}
              y={nestY + 20 + t * (180 + (i % 2) * 70)}
              scale={(1.6 + t * 0.6) * L.k}
              facing={i === 0 ? -1 : 1}
              offset={i * 3}
              speed={0.7}
            />
          );
        })}
      <Title text={L.V ? "Breed them.\nThe eggs\nreally hatch." : "Breed them. Eggs really hatch."} at={0} />
    </Desktop>
  );
};

// ---------- I: the ask ----------
const SWIMMERS = ["painted/p1", "painted/p2", "painted/p6", "painted/p14", "painted/p13", "painted/p8", "painted/p5"];
const SceneAsk: React.FC = () => {
  const f = useCurrentFrame();
  const L = useLayout();
  return (
    <Desktop n={2}>
      <AbsoluteFill style={{ background: "rgba(6,16,34,0.35)" }} />
      {SWIMMERS.map((src, i) => {
        const dir: 1 | -1 = i % 2 ? -1 : 1;
        const speed = 3 + random(`sw${i}`) * 3;
        const span = L.W + 600;
        const start = random(`st${i}`) * span;
        const x = dir === 1 ? ((start + f * speed) % span) - 300 : L.W + 300 - ((start + f * speed) % span);
        const y = (L.V ? 0.12 : 0.12) * L.H + ((i + 0.5) / SWIMMERS.length) * L.H * 0.76;
        return <Fish key={src} src={src} x={x} y={y + Math.sin(f / 12 + i) * 10} scale={L.V ? 1.25 : 1.1} facing={dir} offset={i * 3} />;
      })}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 50%, rgba(6,16,34,0.75) 0%, rgba(6,16,34,0) 65%)" }} />
      <Title text={L.V ? "Would you keep\none on your\ndesktop?" : "Would you keep one\non your desktop?"} at={6} y={L.V ? L.H * 0.36 : L.H * 0.33} size={L.V ? 64 : 70} />
      <Title text="Tell me in the comments ↓" at={26} y={L.V ? L.H * 0.36 + 330 : L.H * 0.33 + 250} size={L.V ? 46 : 48} color={GOLD} font={bodyFont} />
    </Desktop>
  );
};

// ---------- assembly ----------
const FADE = 10;
const SCENES: [React.FC, number][] = [
  [SceneDesktop, 90],
  [SceneHungry, 72],
  [SceneFeed, 140],
  [SceneCoins, 110],
  [SceneGrow, 80],
  [SceneShop, 115],
  [SceneTemper, 90],
  [SceneBreed, 140],
  [SceneAsk, 120],
];
const TOTAL = SCENES.reduce((s, [, d]) => s + d, 0) - FADE * (SCENES.length - 1);

const Gameplay: React.FC = () => (
  <AbsoluteFill style={{ background: "#0a1d36" }}>
    <Audio
      src={staticFile("music.wav")}
      volume={(f) => interpolate(f, [0, 10, TOTAL - 40, TOTAL], [0, 0.75, 0.75, 0], clamp)}
    />
    <TransitionSeries>
      {SCENES.map(([Scene, d], i) => (
        <React.Fragment key={i}>
          {i > 0 && <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} />}
          <TransitionSeries.Sequence durationInFrames={d}>
            <Scene />
          </TransitionSeries.Sequence>
        </React.Fragment>
      ))}
    </TransitionSeries>
  </AbsoluteFill>
);

export const GameplayCompositions = () => (
  <>
    <Composition id="Gameplay16x9" component={Gameplay} durationInFrames={TOTAL} fps={30} width={1920} height={1080} />
    <Composition id="Gameplay9x16" component={Gameplay} durationInFrames={TOTAL} fps={30} width={1080} height={1920} />
  </>
);
