/**
 * The image URL convention.
 *
 * The backend stores the *base* path of a picture -- `/media/menu-items/<id>`
 * -- and writes two files next to it: `<id>-320.jpg` and `<id>-960.jpg`.
 * The same convention lives in `backend/app/services/media.py`.
 *
 * A value that does not start with `/media/` is an ordinary external URL and
 * is used exactly as it is.
 */

export const IMAGE_WIDTHS = [320, 960] as const

export type ImageWidth = (typeof IMAGE_WIDTHS)[number]

/** The URL of one size of a picture. */
export function imageUrl(base: string | null | undefined, width: ImageWidth): string {
  if (!base) return ''
  if (!base.startsWith('/media/')) return base
  return `${base}-${width}.jpg`
}

/** The `srcset` for a picture, or undefined when there is only one size. */
export function imageSrcset(base: string | null | undefined): string | undefined {
  if (!base || !base.startsWith('/media/')) return undefined
  return IMAGE_WIDTHS.map((width) => `${imageUrl(base, width)} ${width}w`).join(', ')
}

/**
 * A stable number for a piece of text, used to pick the colours of the
 * placeholder. The same name always gives the same colours.
 */
export function textHash(text: string): number {
  let hash = 0
  for (let index = 0; index < text.length; index += 1) {
    hash = (hash * 31 + text.charCodeAt(index)) >>> 0
  }
  return hash
}

/** The two colours of the placeholder gradient for a name. */
export function gradientFor(seed: string): { from: string; to: string } {
  const hash = textHash(seed || 'OrderUp')
  const hue = hash % 360
  const second = (hue + 35 + ((hash >> 8) % 55)) % 360
  return {
    from: `hsl(${hue} 68% 90%)`,
    to: `hsl(${second} 62% 74%)`,
  }
}
