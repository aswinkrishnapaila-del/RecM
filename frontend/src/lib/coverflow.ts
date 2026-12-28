export interface CoverflowSlot {
  x: number;
  scale: number;
  rotateY: number;
  zIndex: number;
  opacity: number;
}

export function computeCoverflowSlot(offset: number): CoverflowSlot {
  if (offset === 0) return { x: 0, scale: 1.06, rotateY: 0, zIndex: 20, opacity: 1 };
  const abs = Math.abs(offset);
  const sign = Math.sign(offset);
  return {
    x: sign * (210 + (abs - 1) * 165),
    scale: Number(Math.max(0.72, 0.86 - (abs - 1) * 0.08).toFixed(2)),
    rotateY: -sign * Math.min(34, 18 + (abs - 1) * 6),
    zIndex: Math.max(1, 20 - abs),
    opacity: abs > 3 ? 0 : Number(Math.max(0.4, 1 - abs * 0.18).toFixed(2)),
  };
}
