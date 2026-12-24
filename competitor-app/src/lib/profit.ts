/** Reads a number typed with a comma or a point. null if it is empty or not a number. */
export function typed(text: string): number | null {
  const t = text.replace(/[\s\u00a0\u202f]/g, "").replace(",", ".");
  return /^\d+(\.\d+)?$/.test(t) ? Number(t) : null;
}

/** What 1 sale earns, before other costs. `times` is how many times more must be sold on sale to earn the same; null if a sale earns nothing. */
export function profit(cost: number, price: number, off: number) {
  const salePrice = price * (1 - off / 100), earned = price - cost, onSale = salePrice - cost;
  return { earned, margin: price > 0 ? (earned / price) * 100 : null, salePrice, onSale, times: earned > 0 && onSale > 0 ? earned / onSale : null, mostOff: price > 0 && earned > 0 ? (earned / price) * 100 : 0 };
}
