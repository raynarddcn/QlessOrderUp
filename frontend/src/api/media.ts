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

/**
 * Six soft gradients. A dish keeps the same colour for ever, because the
 * colour is picked by its id and not by its name -- renaming a dish does
 * not change how it looks.
 */
export const GRADIENTS: { from: string; to: string }[] = [
  { from: 'hsl(174 68% 90%)', to: 'hsl(199 62% 76%)' }, // teal
  { from: 'hsl(36 88% 88%)', to: 'hsl(18 78% 76%)' }, // warm
  { from: 'hsl(150 55% 88%)', to: 'hsl(120 45% 74%)' }, // green
  { from: 'hsl(280 62% 90%)', to: 'hsl(322 58% 80%)' }, // plum
  { from: 'hsl(45 90% 88%)', to: 'hsl(32 84% 74%)' }, // amber
  { from: 'hsl(212 72% 90%)', to: 'hsl(248 58% 78%)' }, // blue
]

/** The two colours of the placeholder gradient for an item. */
export function gradientFor(id?: number | null, seed = ''): { from: string; to: string } {
  if (id === null || id === undefined) {
    return GRADIENTS[textHash(seed || 'OrderUp') % GRADIENTS.length]
  }
  return GRADIENTS[Math.abs(id) % GRADIENTS.length]
}
