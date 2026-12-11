function normalizeDecimal(value) {
  let raw = String(value ?? "").trim().replace(/,/g, "");
  if (raw.startsWith(".")) raw = `0${raw}`;
  return raw;
}

function roundHalfUp(value, scale) {
  let raw = normalizeDecimal(value);
  const negative = raw.startsWith("-");
  if (negative) raw = raw.slice(1);
  if (!/^\d+(\.\d+)?$/.test(raw)) return null;
  const [whole, frac = ""] = raw.split(".");
  if (whole.length > 12) return null;
  const keep = (frac + "0".repeat(scale)).slice(0, scale);
  const next = frac.length > scale ? frac[scale] : "0";
  let amount = BigInt(whole) * 10n ** BigInt(scale) + BigInt(keep || "0");
  if (next >= "5") amount += 1n;
  return negative ? -amount : amount;
}

function formatScaled(amount, scale) {
  const negative = amount < 0n;
  const abs = negative ? -amount : amount;
  const text = abs.toString().padStart(scale + 1, "0");
  return `${negative ? "-" : ""}${text.slice(0, -scale)}.${text.slice(-scale)}`;
}

function withCommas(value) {
  const negative = value.startsWith("-");
  const [head, tail] = value.replace("-", "").split(".");
  const grouped = head.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const body = tail !== undefined ? `${grouped}.${tail}` : grouped;
  return negative ? `-${body}` : body;
}

export function money(value) {
  const scaled = roundHalfUp(value, 2);
  if (scaled == null) return "—";
  return withCommas(formatScaled(scaled, 2));
}

export function qty(value) {
  const scaled = roundHalfUp(value, 3);
  if (scaled == null) return "—";
  const trimmed = formatScaled(scaled, 3).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
  return withCommas(trimmed);
}

export function lineAmount(quantity, rate, taxPercent = "0") {
  const left = roundHalfUp(quantity, 3);
  const right = roundHalfUp(rate, 2);
  const tax = roundHalfUp(taxPercent || "0", 2);
  if (left == null || right == null || tax == null) return "0.00";
  const withTax = left * right * (10000n + tax);
  const divisor = 10000000n;
  let whole = withTax / divisor;
  const remainder = withTax % divisor;
  if (remainder * 2n >= divisor) whole += 1n;
  return formatScaled(whole, 2);
}

export function discountFromPercent(subtotal, percent) {
  const base = roundHalfUp(subtotal, 2);
  const rate = roundHalfUp(percent || "0", 2);
  if (base == null || rate == null) return "0.00";
  const product = base * rate;
  const divisor = 10000n;
  let whole = product / divisor;
  const remainder = product % divisor;
  if (remainder * 2n >= divisor) whole += 1n;
  return formatScaled(whole, 2);
}

export function percentFromDiscount(subtotal, amount) {
  const base = roundHalfUp(subtotal, 2);
  const part = roundHalfUp(amount || "0", 2);
  if (base == null || part == null || base === 0n) return "0.00";
  const numerator = part * 10000n;
  let whole = numerator / base;
  const remainder = numerator % base;
  if (remainder * 2n >= base) whole += 1n;
  return formatScaled(whole, 2);
}

export function subtractMoney(left, right) {
  const a = roundHalfUp(left, 2);
  const b = roundHalfUp(right || "0", 2);
  if (a == null) return "0.00";
  if (b == null) return formatScaled(a, 2);
  return formatScaled(a - b, 2);
}

export function sumMoney(values) {
  let total = 0n;
  for (const value of values) {
    const scaled = roundHalfUp(value, 2);
    if (scaled != null) total += scaled;
  }
  return formatScaled(total, 2);
}

export function cleanDecimal(value) {
  const raw = normalizeDecimal(value);
  if (!/^\d+(\.\d+)?$/.test(raw)) return null;
  return raw;
}

export function todayISO() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

export function formatDate(value) {
  if (!value) return "—";
  const [year, month, day] = String(value).slice(0, 10).split("-").map(Number);
  if (!year || !month || !day) return value;
  return new Date(year, month - 1, day).toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function stockTone(product) {
  const onHand = Number(product.quantity_on_hand);
  if (Number.isNaN(onHand)) return "ok";
  if (onHand <= 0) return "bad";
  return "ok";
}

export function purchaseUnitOf(product) {
  return (product?.purchase_unit || product?.unit || "pcs").trim() || "pcs";
}

export function unitsPerPurchase(product) {
  const factor = Number(product?.units_per_purchase || 1);
  return factor > 0 ? factor : 1;
}

export function stockLabel(product, stockValue) {
  const saleUnit = product?.unit || "pcs";
  const stock = stockValue != null ? stockValue : product?.quantity_on_hand;
  const saleText = `${qty(stock)} ${saleUnit}`;
  const purchaseUnit = purchaseUnitOf(product);
  const factor = unitsPerPurchase(product);
  if (!purchaseUnit || purchaseUnit.toLowerCase() === saleUnit.toLowerCase() || factor === 1) {
    return saleText;
  }
  const purchaseQty = product?.purchase_quantity_on_hand != null
    ? product.purchase_quantity_on_hand
    : Number(stock) / factor;
  return `${saleText} · ${qty(purchaseQty)} ${purchaseUnit}`;
}

export function greeting(date = new Date()) {
  const hour = date.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}
