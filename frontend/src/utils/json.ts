export type JsonTokenKind = 'key' | 'string' | 'number' | 'literal' | 'punctuation'

export interface JsonToken {
  text: string
  kind: JsonTokenKind
}

// A key is a string followed by a colon; everything else is matched in order of appearance.
const TOKEN = /("(?:\\.|[^"\\])*")(\s*:)?|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|\b(true|false|null)\b|([^"\d\-tfn]+|.)/g

// An array holding only strings, numbers and literals.
const FLAT_ARRAY = /\[\n\s*((?:"(?:\\.|[^"\\])*"|[^"[\]{}])*?)\n\s*\]/g

/** Pretty-printed JSON with arrays of plain values kept on one line. */
export function compactJson(value: unknown): string {
  return JSON.stringify(value, null, 2).replace(
    FLAT_ARRAY,
    (_, items: string) => `[${items.split(/,\n\s*/).join(', ')}]`,
  )
}

/** Splits pretty-printed JSON into tokens for syntax colouring; joined back, they give the input. */
export function jsonTokens(value: unknown): JsonToken[] {
  const tokens: JsonToken[] = []
  for (const match of compactJson(value).matchAll(TOKEN)) {
    const [, str, colon, num, literal, other] = match
    if (str !== undefined) {
      tokens.push({ text: str, kind: colon ? 'key' : 'string' })
      if (colon) tokens.push({ text: colon, kind: 'punctuation' })
    } else if (num !== undefined) tokens.push({ text: num, kind: 'number' })
    else if (literal !== undefined) tokens.push({ text: literal, kind: 'literal' })
    else tokens.push({ text: other ?? match[0], kind: 'punctuation' })
  }
  return tokens
}
