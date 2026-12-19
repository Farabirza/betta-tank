import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  random,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadPixel } from "@remotion/google-fonts/PressStart2P";
import { loadFont as loadNunito } from "@remotion/google-fonts/Nunito";

export const pixelFont = loadPixel("normal", { weights: ["400"] }).fontFamily;
export const bodyFont = loadNunito("normal", { weights: ["600", "800"] }).fontFamily;

export const INK = "#fff8e7";
export const GOLD = "#ffd35c";
export const SHADOW = "0 4px 0 rgba(5,20,40,0.55), 0 0 24px rgba(5,20,40,0.6)";

const pix: React.CSSProperties = { imageRendering: "pixelated" };

// Adult fish sprite: 186x130, mouth at (175, 66). Positioned by its mouth.
export const FISH_W = 186;
export const FISH_H = 130;

export const Fish: React.FC<{
  src: string; // e.g. "painted/p1" or "types/halfmoon"
  x: number; // mouth x
  y: number; // mouth y
  scale?: number;
  facing?: 1 | -1;
  offset?: number;
  speed?: number; // game frames advanced per video frame
  prefix?: string;
  flare?: [number, number]; // open gills: the game's flare.png head drawn over the body at this corner
  style?: React.CSSProperties;
}> = ({ src, x, y, scale = 1, facing = 1, offset = 0, speed = 0.5, prefix = "swim_", flare, style }) => {
  const frame = useCurrentFrame();
  const idx = flare ? 0 : Math.floor((frame + offset) * speed) % 16;
  const file = `${prefix}${idx}.png`;
  const baby = prefix === "baby_";
  const w = (baby ? 95 : FISH_W) * scale;
  const h = (baby ? 53 : FISH_H) * scale;
  const mx = (baby ? 93 : 175) * scale;
  const my = (baby ? 26 : 66) * scale;
  return (
    <div
      style={{
        position: "absolute",
        width: w,
        height: h,
        left: facing === 1 ? x - mx : x - (w - mx),
        top: y - my,
        transform: `scaleX(${facing})`,
        filter: "drop-shadow(0 10px 14px rgba(0,10,30,0.35))",
        ...style,
      }}
    >
      <Img src={staticFile(`${src}/${file}`)} style={{ position: "absolute", left: 0, top: 0, width: w, height: h, ...pix }} />
      {flare && (
        <Img
          src={staticFile(`${src}/flare.png`)}
          style={{ position: "absolute", left: flare[0] * scale, top: flare[1] * scale, width: 36 * scale, height: 32 * scale, ...pix }}
        />
      )}
    </div>
  );
};

// flare-head corners from each painted fish's meta.json (adult)
export const FLARE: Record<string, [number, number]> = {
  "painted/p1": [136, 60],
  "painted/p9": [136, 60],
  "painted/p13": [128, 60],
};

export const Sprite: React.FC<{
  file: string;
  x: number;
  y: number;
  w: number;
  h: number;
  style?: React.CSSProperties;
}> = ({ file, x, y, w, h, style }) => (
  <Img
    src={staticFile(file)}
    style={{ position: "absolute", left: x - w / 2, top: y - h / 2, width: w, height: h, ...pix, ...style }}
  />
);

export const Wallpaper: React.FC<{ n: number; zoom?: [number, number]; dim?: number }> = ({
  n,
  zoom = [1.04, 1.1],
  dim = 0,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const s = interpolate(frame, [0, durationInFrames], zoom);
  return (
    <AbsoluteFill>
      <Img
        src={staticFile(`bg/bg${n}.png`)}
        style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${s})`, ...pix }}
      />
      {dim > 0 && <AbsoluteFill style={{ background: `rgba(6,18,38,${dim})` }} />}
    </AbsoluteFill>
  );
};

export const Bubbles: React.FC<{ count?: number; seed?: string; area?: [number, number, number, number] }> = ({
  count = 26,
  seed = "b",
  area = [0, 0, 1920, 1080],
}) => {
  const frame = useCurrentFrame();
  const [ax, ay, aw, ah] = area;
  return (
    <>
      {new Array(count).fill(0).map((_, i) => {
        const size = [8, 12, 16][Math.floor(random(`${seed}s${i}`) * 3)];
        const sc = 2 + random(`${seed}k${i}`) * 1.5;
        const speed = 1.4 + random(`${seed}v${i}`) * 2.2;
        const period = ah + 120;
        const y = ay + ah + 40 - ((random(`${seed}y${i}`) * period + frame * speed) % period);
        const x = ax + random(`${seed}x${i}`) * aw + Math.sin(frame / 18 + i) * 10;
        return (
          <Sprite
            key={i}
            file={`items/bubble_${[8, 12, 16].indexOf(size)}.png`}
            x={x}
            y={y}
            w={size * sc}
            h={size * sc}
            style={{ opacity: 0.85 }}
          />
        );
      })}
    </>
  );
};

export const Caption: React.FC<{
  text: string;
  at: number;
  x?: number;
  y?: number;
  size?: number;
  align?: "left" | "center";
  color?: string;
  font?: string;
}> = ({ text, at, x = 120, y = 110, size = 62, align = "left", color = INK, font = pixelFont }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - at, fps, config: { damping: 14, mass: 0.7 } });
  return (
    <div
      style={{
        position: "absolute",
        left: align === "center" ? 0 : x,
        width: align === "center" ? "100%" : undefined,
        top: y,
        textAlign: align,
        fontFamily: font,
        fontWeight: font === pixelFont ? 400 : 800,
        fontSize: size,
        lineHeight: 1.35,
        color,
        textShadow: SHADOW,
        opacity: interpolate(p, [0, 1], [0, 1]),
        transform: `translateY(${interpolate(p, [0, 1], [40, 0])}px)`,
        whiteSpace: "pre-line",
        fontVariantLigatures: "none",
      }}
    >
      {text}
    </div>
  );
};

export const Cursor: React.FC<{ x: number; y: number; pressed?: boolean }> = ({ x, y, pressed }) => (
  <svg
    width={44}
    height={60}
    viewBox="0 0 22 30"
    style={{ position: "absolute", left: x - 4, top: y - 2, transform: `scale(${pressed ? 0.85 : 1})`, transformOrigin: "0 0" }}
  >
    <path d="M2 2 L2 24 L8 18.5 L12 27 L15.5 25.5 L11.5 17 L19 17 Z" fill="white" stroke="#111" strokeWidth={1.6} strokeLinejoin="round" />
  </svg>
);
