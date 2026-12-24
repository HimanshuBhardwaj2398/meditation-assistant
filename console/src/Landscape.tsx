import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";

// Coordinates are in the painting's 1586 × 992 space. Each cluster pivots
// from a twig. The leaves turn individually as the breeze passes through.
const twigs = [
  [650, 187, 0.8],
  [735, 266, 1],
  [821, 375, 0.88],
  [764, 405, 0.69],
  [879, 305, 0.82],
  [964, 264, 1],
  [1005, 187, 0.91],
  [770, 82, 1],
  [1100, 121, 1.1],
  [1226, 186, 1.06],
  [1292, 235, 0.96],
  [1350, 290, 1.15],
  [1218, 379, 0.8],
  [1177, 398, 0.7],
  [1107, 365, 0.66],
  [1464, 367, 0.94],
];
const pigments = ["#586f43", "#a4a356", "#6f803e", "#97a05d", "#42633f"];

function createScene(ctx: CanvasRenderingContext2D) {
  const leaf = new Path2D("M0 8 C-13 -2 -20 16 -8 26 Q0 33 1 43 Q2 34 10 25 C21 13 12 -2 0 8Z");
  const veins = new Path2D("M0 8Q-1 23 1 38 M0 17L-9 12 M0 23L10 15 M0 27L-8 21");
  const water = new Path2D("M540 634 L1149 634 L1114 711 L1013 758 L889 826 L540 870Z");
  // Stable positions prevent sparkle noise. The nearer waves appear wider
  // and travel farther per second than the small ripples at the far bank.
  const waves = Array.from({ length: 190 }, (_, i) => {
    const depth = ((i * 0.618034) % 1) ** 1.6;
    return {
      y: 636 + depth * 219,
      speed: 12 + depth * 28,
      width: (15 + depth * 52) * (1.1 + 0.5 * Math.sin(i * 17)),
      phase: i * 137.5,
    };
  });
  return (time: number) => {
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.save();
    ctx.clip(water);
    for (const { y, speed, width, phase } of waves) {
      const x = 1230 - ((phase + speed * time) % 700);
      const crest = Math.sin(phase + time * 1.8 + x * 0.014);
      const distance = Math.abs(x - 1032) / (38 + (y - 636) * 0.32);
      const reflection = Math.max(0, 1 - distance);
      const fade = Math.max(0, Math.min(1, (x - 656) / 205));
      const length = width * (0.88 + crest * 0.24);
      ctx.globalAlpha = fade * (0.65 + crest * 0.35) * (0.52 + reflection * 0.47);
      ctx.fillStyle = Math.sin(phase) > 0 ? "#fff6dc" : "#86a494";
      const top = y + 1.6 * crest;
      ctx.beginPath();
      ctx.moveTo(x - length, top);
      ctx.quadraticCurveTo(x, top - speed * 0.09, x + length, top + crest);
      ctx.quadraticCurveTo(x, top + 1, x - length, top);
      ctx.fill();
      if (reflection > 0) {
        ctx.globalAlpha = reflection * (0.72 + crest * 0.28);
        ctx.fillStyle = "#fff9d8";
        ctx.fill();
      }
    }
    ctx.restore();
    twigs.forEach(([x, y, size], i) => {
      const wind = time * 1.55 - x * 0.009 + y * 0.004;
      const sway = Math.sin(wind) * 0.26 + Math.sin(wind * 1.7) * 0.12;
      ctx.save();
      ctx.translate(x, y);
      ctx.scale(size, size);
      ctx.rotate(sway + Math.sin(i) * 0.34);
      ctx.globalAlpha = 0.68;
      ctx.strokeStyle = "#74623f";
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.quadraticCurveTo(1, 9, -5, 17);
      ctx.stroke();
      ctx.translate(-5, 17);
      for (let j = -1; j <= 1; j++) {
        const flutter = Math.sin(wind * 2.6 + i + j * 2);
        ctx.save();
        ctx.rotate(j * 0.92 + flutter * 0.18);
        ctx.scale(0.77 + flutter * 0.2, 1 - Math.abs(j) * 0.19);
        ctx.fillStyle = pigments[(i * 3 + j + 1) % pigments.length];
        ctx.globalAlpha = 0.7 + flutter * 0.13;
        ctx.fill(leaf);
        ctx.strokeStyle = "#f7e7bc";
        ctx.globalAlpha = 0.45;
        ctx.lineWidth = 0.8;
        ctx.stroke(veins);
        ctx.restore();
      }
      ctx.restore();
    });
  };
}

const motionQuery = "(prefers-reduced-motion: reduce)";
function initialPause() {
  if (matchMedia(motionQuery).matches) return true;
  try {
    return localStorage.getItem("inward.pause") === "true";
  } catch {
    return false;
  }
}

export function Landscape({ children }: { children?: React.ReactNode }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [paused, setPaused] = useState(initialPause);
  const elapsed = useRef(0);

  useEffect(() => {
    const preference = matchMedia(motionQuery);
    const update = () => setPaused(initialPause());
    preference.addEventListener("change", update);
    return () => preference.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (!ctx) return;
    const draw = createScene(ctx);
    draw(elapsed.current);
    if (paused) return;
    let last = performance.now();
    let frame: number;
    function tick(now: number) {
      const delta = now - last;
      if (delta >= 1000 / 30 - 1) {
        elapsed.current += Math.min(delta, 100) / 1000;
        draw(elapsed.current);
        last = now;
      }
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [paused]);

  const label = paused ? "Play landscape animation" : "Pause landscape animation";
  return (
    <>
      <div className="scenery" aria-hidden="true">
        <canvas ref={canvas} width={1586} height={992} />
      </div>
      <div className="welcome-actions">
        <button
          type="button"
          className="motion-toggle"
          aria-label={label}
          title={label}
          onClick={() => {
            setPaused(!paused);
            try {
              localStorage.setItem("inward.pause", String(!paused));
            } catch {
              // The toggle still works when storage is disabled.
            }
          }}
        >
          {paused ? <Play size={18} /> : <Pause size={18} />}
        </button>
        {children}
      </div>
    </>
  );
}
