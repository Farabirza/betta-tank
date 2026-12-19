import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, random, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { bodyFont, FLARE, Bubbles, Caption, Fish, GOLD, INK, pixelFont, SHADOW, Sprite, Wallpaper } from "./kit";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// ---------- Scene 4: breeding ----------
const Nest: React.FC<{ grow: number }> = ({ grow }) => {
  const n = Math.floor(grow * 46);
  return (
    <>
      {new Array(n).fill(0).map((_, i) => {
        const a = random(`na${i}`) * Math.PI;
        const r = random(`nr${i}`);
        const x = 960 + Math.cos(a) * 230 * r * 1.2;
        const y = 120 + Math.sin(a) * 40 * r;
        const s = [8, 12, 16][Math.floor(random(`ns${i}`) * 3)];
        return <Sprite key={i} file={`items/bubble_${[8, 12, 16].indexOf(s)}.png`} x={x} y={y} w={s * 3} h={s * 3} />;
      })}
    </>
  );
};

const OFFSPRING = ["painted/p2", "painted/p14", "painted/p9", "painted/p11", "painted/p12"];

export const Breed: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const a = f * 0.055;
  const r = 230;
  const pos = (ang: number) => ({ x: 960 + Math.cos(ang) * r * 1.4, y: 470 + Math.sin(ang) * r * 0.45 });
  // moving counter-clockwise on screen: facing follows the sign of dx/dt = -sin(ang)
  const face = (ang: number): 1 | -1 => (-Math.sin(ang) >= 0 ? 1 : -1);
  const parentsOut = interpolate(f, [96, 112], [1, 0], clamp);
  const heart = spring({ frame: f - 48, fps, config: { damping: 9 } });
  const eggs = interpolate(f, [70, 90], [0, 1], clamp);
  return (
    <AbsoluteFill>
      <Wallpaper n={4} dim={0.15} />
      <Bubbles count={12} seed="breed" />
      <Nest grow={interpolate(f, [0, 50], [0.2, 1], clamp)} />
      {new Array(7).fill(0).map((_, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: 900 + i * 18 + (i % 2) * 6,
            top: 150 + (i % 3) * 6,
            width: 16,
            height: 16,
            borderRadius: 8,
            background: "radial-gradient(circle at 35% 35%, #fffaf0, #e8dcc4)",
            opacity: eggs,
            transform: `scale(${eggs})`,
          }}
        />
      ))}
      <div style={{ opacity: parentsOut }}>
        <Fish src="painted/p13" {...pos(a)} scale={1.7} facing={face(a)} />
        <Fish src="painted/p5" {...pos(a + Math.PI)} scale={1.7} facing={face(a + Math.PI)} offset={5} />
        <div
          style={{
            position: "absolute",
            left: 960 - 60,
            top: 420 - 60,
            width: 120,
            fontSize: 110,
            lineHeight: 1,
            textAlign: "center",
            color: "#ff5c8a",
            transform: `scale(${heart * (1 + Math.sin(f / 5) * 0.06)})`,
            opacity: heart,
            textShadow: SHADOW,
          }}
        >
          ♥
        </div>
      </div>
      {OFFSPRING.map((src, i) => {
        const t0 = 104 + i * 6;
        const p = interpolate(f, [t0, t0 + 24], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
        if (p <= 0) return null;
        const tx = 300 + i * 330;
        const ty = 640 + (i % 2) * 70;
        return (
          <Fish
            key={src}
            src={src}
            x={interpolate(p, [0, 1], [960, tx + 120])}
            y={interpolate(p, [0, 1], [170, ty]) + Math.sin(f / 12 + i) * 10}
            scale={interpolate(p, [0, 1], [0.4, 1.35])}
            facing={i % 2 ? -1 : 1}
            offset={i * 4}
            style={{ opacity: p }}
          />
        );
      })}
      <Caption text="Breed them." at={6} y={270} size={60} />
      <Caption text={"Every baby is one of a kind."} at={110} y={890} size={64} align="center" color={GOLD} font={bodyFont} />
      <div
        style={{
          position: "absolute",
          left: 0,
          width: "100%",
          top: 975,
          textAlign: "center",
          fontFamily: bodyFont,
          fontWeight: 800,
          fontSize: 40,
          color: INK,
          textShadow: SHADOW,
          opacity: interpolate(f, [124, 138], [0, 1], clamp),
        }}
      >
        Koi · Galaxy · Dragon Scale · Samurai · Alien · shimmer · giants
      </div>
    </AbsoluteFill>
  );
};

// ---------- Scene 5: features montage ----------
const Panel: React.FC<{ i: number; title: string; children: React.ReactNode }> = ({ i, title, children }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: f - i * 7, fps, config: { damping: 15 } });
  const col = i % 2;
  const row = Math.floor(i / 2);
  return (
    <div
      style={{
        position: "absolute",
        left: 90 + col * 890,
        top: 90 + row * 470,
        width: 850,
        height: 430,
        borderRadius: 28,
        overflow: "hidden",
        border: "3px solid rgba(255,248,231,0.85)",
        boxShadow: "0 18px 40px rgba(0,0,0,0.45)",
        transform: `scale(${interpolate(p, [0, 1], [0.85, 1])})`,
        opacity: p,
        background: "#0c2340",
      }}
    >
      {children}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 0,
          padding: "16px 28px",
          background: "linear-gradient(transparent, rgba(4,14,30,0.9))",
          fontFamily: bodyFont,
          fontWeight: 800,
          fontSize: 46,
          color: INK,
          textShadow: SHADOW,
        }}
      >
        {title}
      </div>
    </div>
  );
};

const ShowPanel: React.FC = () => {
  const f = useCurrentFrame();
  const rows = [
    ["Mochi", 96, true],
    ["Ember", 88, false],
    ["Pearl", 81, false],
  ] as const;
  return (
    <AbsoluteFill>
      <Img src={staticFile("bg/bg5.png")} style={{ width: "100%", height: "100%", objectFit: "cover", imageRendering: "pixelated" }} />
      <Fish src="painted/p8" x={420} y={190 + Math.sin(f / 10) * 8} scale={1.55} />
      <div style={{ position: "absolute", right: 40, top: 40, display: "flex", flexDirection: "column", gap: 10 }}>
        {rows.map(([n, s, win], k) => (
          <div
            key={n}
            style={{
              display: "flex",
              gap: 18,
              alignItems: "center",
              padding: "8px 18px",
              borderRadius: 12,
              background: win ? "rgba(255,211,92,0.92)" : "rgba(8,24,48,0.75)",
              color: win ? "#3a2400" : INK,
              fontFamily: bodyFont,
              fontWeight: 800,
              fontSize: 30,
              opacity: interpolate(f, [20 + k * 6, 30 + k * 6], [0, 1], clamp),
            }}
          >
            <span>{k + 1}.</span>
            <span style={{ width: 110 }}>{n}</span>
            <span>{s}</span>
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

const WallpaperPanel: React.FC = () => {
  const f = useCurrentFrame();
  const k = Math.floor(f / 14) % 9;
  return (
    <AbsoluteFill>
      <Img src={staticFile(`bg/bg${k}.png`)} style={{ width: "100%", height: "100%", objectFit: "cover", imageRendering: "pixelated" }} />
    </AbsoluteFill>
  );
};

const HelperPanel: React.FC = () => {
  const f = useCurrentFrame();
  const snailX = interpolate(f, [0, 165], [60, 520]);
  const crabX = interpolate(f, [0, 165], [820, 180]);
  const coins = [200, 330, 470, 640];
  return (
    <AbsoluteFill>
      <Img
        src={staticFile("bg/bg7.png")}
        style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 92%", imageRendering: "pixelated" }}
      />
      {coins.map((cx, k) => {
        const taken = k < 2 ? snailX + 60 > cx : crabX - 60 < cx;
        return taken ? null : (
          <Sprite key={cx} file={`items/coin_${k % 2 ? "gold" : "silver"}_${Math.floor(f / 3) % 4}.png`} x={cx} y={300} w={64} h={64} />
        );
      })}
      <Sprite file={`helpers/snail/swim_${Math.floor(f / 2) % 16}.png`} x={snailX} y={300} w={76 * 2.4} h={40 * 2.4} />
      <Sprite
        file={`helpers/hermit/swim_${Math.floor(f / 2) % 16}.png`}
        x={crabX}
        y={295}
        w={61 * 2.4}
        h={52 * 2.4}
        style={{ transform: "scaleX(-1)" }}
      />
    </AbsoluteFill>
  );
};

const BookPanel: React.FC = () => {
  const f = useCurrentFrame();
  const filled = Math.floor(interpolate(f, [10, 150], [20, 140], clamp));
  return (
    <AbsoluteFill style={{ background: "linear-gradient(135deg,#f3e3c3,#d9c193)" }}>
      <div
        style={{
          position: "absolute",
          left: 40,
          top: 34,
          display: "grid",
          gridTemplateColumns: "repeat(15, 44px)",
          gap: 6,
        }}
      >
        {new Array(165).fill(0).map((_, k) => {
          const on = random(`book${k}`) * 165 < filled;
          return (
            <div
              key={k}
              style={{
                width: 44,
                height: 22,
                borderRadius: 5,
                background: on ? `hsl(${(k * 37) % 360} 70% 55%)` : "rgba(90,60,20,0.18)",
                border: on ? "2px solid rgba(255,255,255,0.6)" : "2px dashed rgba(90,60,20,0.3)",
              }}
            />
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

export const Features: React.FC = () => (
  <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 40%, #1f4d78 0%, #0a1d36 80%)" }}>
    <Panel i={0} title="Daily fish shows">
      <ShowPanel />
    </Panel>
    <Panel i={1} title="9 pixel wallpapers">
      <WallpaperPanel />
    </Panel>
    <Panel i={2} title="Snail & crab collect coins">
      <HelperPanel />
    </Panel>
    <Panel i={3} title="Collection book: 165 looks">
      <BookPanel />
    </Panel>
  </AbsoluteFill>
);

// ---------- Scene 6: end card ----------
export const EndCard: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const logo = spring({ frame: f - 10, fps, config: { damping: 12 } });
  const flare = f > 40 && f < 70;
  return (
    <AbsoluteFill>
      <Wallpaper n={2} dim={0.35} zoom={[1.1, 1.02]} />
      <Bubbles count={24} seed="end" />
      <Fish
        src="painted/p1"
        x={1180}
        y={330 + Math.sin(f / 14) * 12}
        scale={2.8}
        flare={flare ? FLARE["painted/p1"] : undefined}
      />
      <div
        style={{
          position: "absolute",
          width: "100%",
          top: 520,
          textAlign: "center",
          fontFamily: pixelFont,
          fontWeight: 400,
          fontSize: 130,
          color: INK,
          textShadow: "0 8px 0 #c2272f, 0 14px 30px rgba(0,0,0,0.6)",
          transform: `scale(${logo})`,
        }}
      >
        Betta Tank
      </div>
      <Caption text="A pixel betta that lives on your desktop." at={30} y={760} size={52} align="center" font={bodyFont} />
      <Caption text="Free for Windows  ·  github.com/Farabirza/betta-tank" at={45} y={860} size={44} align="center" color={GOLD} font={bodyFont} />
    </AbsoluteFill>
  );
};
