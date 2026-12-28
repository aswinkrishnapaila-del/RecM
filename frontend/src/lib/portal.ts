export interface PortalStill {
  title: string;
  year?: number | string | null;
  posterUrl?: string;
}

export function computeParallax(x: number, y: number, w: number, h: number) {
  if (w <= 0 || h <= 0) return { px: 0, py: 0 };
  const clamp = (v: number) => Math.max(-1, Math.min(1, v));
  return { px: clamp((x / w) * 2 - 1), py: clamp((y / h) * 2 - 1) };
}
