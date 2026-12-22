const formatters = new Map<string, { format: Intl.NumberFormat; digits: number } | null>();

function formatterFor(currency: string) {
  if (!formatters.has(currency)) {
    try {
      const format = new Intl.NumberFormat("en-US", { style: "currency", currency });
      formatters.set(currency, {
        format,
        digits: format.resolvedOptions().maximumFractionDigits ?? 2,
      });
    } catch {
      formatters.set(currency, null);
    }
  }
  return formatters.get(currency) ?? null;
}

/** Formats an integer minor-unit amount; the server remains the source of every total. */
export function formatMoney(minorUnits: number, currency: string): string {
  const entry = formatterFor(currency);
  if (!entry) return `${(minorUnits / 100).toFixed(2)} ${currency}`;
  return entry.format.format(minorUnits / 10 ** entry.digits);
}
