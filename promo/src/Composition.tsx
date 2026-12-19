import React from "react";
import { AbsoluteFill, Composition, interpolate, staticFile } from "remotion";
import { Audio } from "@remotion/media";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { FeedEarn, Hook, Types } from "./scenes1";
import { Breed, EndCard, Features } from "./scenes2";

const FADE = 15;
const SCENES: [React.FC, number][] = [
  [Hook, 135],
  [FeedEarn, 195],
  [Types, 180],
  [Breed, 195],
  [Features, 165],
  [EndCard, 135],
];
const TOTAL = SCENES.reduce((s, [, d]) => s + d, 0) - FADE * (SCENES.length - 1);

type Props = { music: boolean };

export const BettaPromo: React.FC<Props> = ({ music }) => (
  <AbsoluteFill style={{ background: "#0a1d36" }}>
    {music && (
      <Audio
        src={staticFile("music.wav")}
        volume={(f) => interpolate(f, [0, 15, TOTAL - 45, TOTAL], [0, 0.8, 0.8, 0], { extrapolateRight: "clamp" })}
      />
    )}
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

export const MyComposition = () => (
  <Composition
    id="BettaPromo"
    component={BettaPromo}
    durationInFrames={TOTAL}
    fps={30}
    width={1920}
    height={1080}
    defaultProps={{ music: true }}
  />
);
