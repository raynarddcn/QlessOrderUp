/** Money is always whole TWD -- there are no decimals anywhere in the app. */

export function useMoney() {
  function format(amount: number): string {
    return `NT$${amount.toLocaleString('en-US')}`
  }

  /** A price change, e.g. "+NT$10" or "-NT$5". */
  function formatDelta(amount: number): string {
    if (amount === 0) return ''
    return amount > 0 ? `+NT$${amount}` : `-NT$${Math.abs(amount)}`
  }

  return { format, formatDelta }
}
