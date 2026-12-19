// ─────────────────────────────────────────────────────────────
// Server text measurement for SVG wrapping (MCP export).
//
// svg-export measures text with a DOM canvas in the browser. On the server there
// is none, so wrapping fell back to a Latin average and ignored the real font.
// This loads @napi-rs/canvas, registers the mounted font files (/app/fonts, see
// docker/fonts.conf) so server widths match the browser's. Loaded through a
// non-literal specifier, like sharp, so the client bundle never includes it.
// ─────────────────────────────────────────────────────────────

import { readdir } from 'node:fs/promises'
import path from 'node:path'
import { setServerTextMeasure } from '@/lib/svg-export'

/** Mount point of the font directory in the runner image (Dockerfile + docker/fonts.conf). */
const FONT_DIR = '/app/fonts'

let ready: Promise<boolean> | null = null

/** Installs the measure once. Resolves false (approximate widths) when the native
 *  module cannot load, e.g. on Workers or a stripped deployment. */
export function ensureServerTextMeasure(): Promise<boolean> {
  ready ??= install()
  return ready
}

async function install(): Promise<boolean> {
  try {
    const specifier = '@napi-rs/canvas'
    const { GlobalFonts, createCanvas } = (await import(/* turbopackIgnore: true */ specifier)) as typeof import('@napi-rs/canvas')
    const files = await readdir(FONT_DIR).catch(() => [] as string[])
    for (const f of files) {
      if (f.toLowerCase().endsWith('.ttf')) GlobalFonts.registerFromPath(path.join(FONT_DIR, f))
    }
    const ctx = createCanvas(1, 1).getContext('2d')
    setServerTextMeasure((text, fontFamily, fontSize, bold) => {
      ctx.font = `${bold ? '700' : '400'} ${fontSize}px ${fontFamily}`
      return ctx.measureText(text).width
    })
    return true
  } catch (err) {
    console.warn('[server-text-measure] native canvas unavailable, using approximate widths:', (err as Error).message)
    return false
  }
}
