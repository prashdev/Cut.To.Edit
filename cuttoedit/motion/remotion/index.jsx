import React from "react";
import {Composition, Easing, getInputProps, interpolate, registerRoot, staticFile, useCurrentFrame} from "remotion";

const {text, size, seconds} = {text: "Title", size: 150, seconds: 2.8, ...getInputProps()};
const ease = Easing.bezier(0.16, 1, 0.3, 1);
const at = (frame, from, length, a, b) => interpolate(frame, [from * 30, (from + length) * 30], [a, b], {easing: ease, extrapolateLeft: "clamp", extrapolateRight: "clamp"});

const Title = () => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [(seconds - 0.4) * 30, (seconds - 0.05) * 30], [1, 0], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  return (
    <div style={{position: "absolute", inset: 0, color: "#FFF6DF", textAlign: "center", opacity: out}}>
      <style>{`@font-face{font-family:'Title Face';src:url(${staticFile("font.woff2")}) format("woff2")}`}</style>
      <div style={{position: "absolute", left: 70, width: 940, top: 800, height: 260, lineHeight: "260px", whiteSpace: "pre", fontFamily: "'Title Face', Georgia, serif", fontSize: size, textShadow: "0 4px 30px rgba(0,0,0,.45)"}}>
        {[...text].map((c, i) => (
          <span key={i} style={{display: "inline-block", whiteSpace: "pre", opacity: at(frame, i * 0.04, 0.7, 0, 1), transform: `translateY(${at(frame, i * 0.04, 0.7, 150, 0)}px) rotate(${at(frame, i * 0.04, 0.7, 7, 0)}deg)`}}>{c}</span>
        ))}
      </div>
      <div style={{position: "absolute", left: 390, top: 1080, width: 300, height: 5, background: "#FFF6DF", transform: `scaleX(${at(frame, 0.45, 0.8, 0, 1)})`}} />
    </div>
  );
};

registerRoot(() => <Composition id="title" component={Title} width={1080} height={1920} fps={30} durationInFrames={Math.round(seconds * 30)} />);
