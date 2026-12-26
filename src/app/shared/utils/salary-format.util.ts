/** Presentation only: format an already supplied dollar amount, never calculate a salary. */
export function formatSalaryDollars(amount: number | null | undefined, plus = false, afterPoint?: number): string {
  if (amount == null || !Number.isFinite(amount)) return 'N/A';
  const absolute = Math.abs(amount);
  const sign = amount < 0 ? '- ' : plus ? '+ ' : '';
  const precision = afterPoint ?? (absolute === 0 || absolute >= 1_000_000 ? 1 : 2);
  const millions = (absolute / 1_000_000).toFixed(precision);
  // Preserve the usual million precision, but never render a nonzero whole-dollar amount as zero.
  if (absolute > 0 && Number(millions) === 0) {
    return sign + '$' + absolute.toLocaleString('en-US', { maximumFractionDigits: 2 });
  }
  return sign + '$' + millions + ' Mio.';
}
