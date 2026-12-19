/** Inspect ZIP central/local headers before JSZip can normalize names or inflate entries. */
import JSZip from 'jszip'

export const MAX_COMPRESSED = 128 * 1024 ** 2
export function ensure(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message)
}
export const decode = (bytes: Uint8Array) => new TextDecoder('utf-8', { fatal: true }).decode(bytes)
export const safePath = (name: string) => /^[A-Za-z0-9_./-]+$/.test(name) && !name.startsWith('/') && !name.endsWith('/') && name.split('/').every(p => p !== '.' && p !== '..' && p !== '')
export async function sha256(bytes: Uint8Array): Promise<string> {
  ensure(globalThis.crypto?.subtle, 'SHA-256 needs HTTPS or localhost. Serve the site over HTTP locally; do not open index.html with file://.')
  const digest = await crypto.subtle.digest('SHA-256', new Uint8Array(bytes).buffer)
  return Array.from(new Uint8Array(digest), v => v.toString(16).padStart(2, '0')).join('')
}

export function inspectZip(bytes: Uint8Array, allowed: (name: string) => boolean, maxFiles = 18, maxTotal = 256 * 1024 ** 2) {
  ensure(bytes.length <= MAX_COMPRESSED && bytes.length >= 22, 'ZIP is empty, malformed or exceeds 128 MiB')
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  let end = bytes.length - 22
  while (end >= Math.max(0, bytes.length - 65557) && view.getUint32(end, true) !== 0x06054b50) end--
  ensure(end >= 0 && view.getUint32(end, true) === 0x06054b50 && end + 22 + view.getUint16(end + 20, true) === bytes.length, 'Malformed ZIP end record')
  ensure(view.getUint16(end + 4, true) === 0 && view.getUint16(end + 6, true) === 0, 'Multipart ZIP is unsupported')
  const count = view.getUint16(end + 10, true)
  ensure(count === view.getUint16(end + 8, true) && count > 0 && count <= maxFiles, 'Excessive or invalid ZIP entry count')
  let offset = view.getUint32(end + 16, true)
  ensure(offset + view.getUint32(end + 12, true) === end, 'ZIP64 or inconsistent central directory')
  let total = 0
  const entries = new Map<string, { size: number; crc: number }>()
  const ranges: [number, number][] = []
  const centralStart = offset
  for (let i = 0; i < count; i++) {
    ensure(offset + 46 <= end && view.getUint32(offset, true) === 0x02014b50, 'Malformed ZIP directory entry')
    const flags = view.getUint16(offset + 8, true), method = view.getUint16(offset + 10, true)
    const compressed = view.getUint32(offset + 20, true), size = view.getUint32(offset + 24, true)
    const nameLength = view.getUint16(offset + 28, true), extra = view.getUint16(offset + 30, true), comment = view.getUint16(offset + 32, true)
    const next = offset + 46 + nameLength + extra + comment
    ensure(next <= end, 'Truncated ZIP directory')
    const name = decode(bytes.subarray(offset + 46, offset + 46 + nameLength))
    ensure(safePath(name) && allowed(name), `Unexpected or unsafe ZIP entry: ${name}`)
    ensure(!entries.has(name), `Duplicate ZIP entry: ${name}`)
    ensure(!(flags & 1) && !(flags & 0x40) && [0, 8].includes(method), 'Encrypted or unsupported ZIP entry')
    ensure(((view.getUint32(offset + 38, true) >>> 16) & 0xf000) !== 0xa000, 'ZIP symlinks are forbidden')
    ensure(view.getUint16(offset + 34, true) === 0 && size <= 128 * 1024 ** 2, 'Oversized or multipart ZIP entry')
    total += size
    ensure(total <= maxTotal, 'Decompressed ZIP exceeds the size budget')
    const local = view.getUint32(offset + 42, true)
    ensure(local + 30 <= centralStart && view.getUint32(local, true) === 0x04034b50, 'Invalid local ZIP header')
    const localNameLength = view.getUint16(local + 26, true), localExtra = view.getUint16(local + 28, true)
    const payloadStart = local + 30 + localNameLength + localExtra
    ensure(payloadStart + compressed <= centralStart && decode(bytes.subarray(local + 30, local + 30 + localNameLength)) === name, 'Local ZIP name/size mismatch')
    ensure(view.getUint16(local + 6, true) === flags && view.getUint16(local + 8, true) === method, 'Local ZIP flags/compression mismatch')
    if (!(flags & 8)) ensure(view.getUint32(local + 18, true) === compressed && view.getUint32(local + 22, true) === size, 'Local ZIP declared size mismatch')
    ranges.push([local, payloadStart + compressed])
    entries.set(name, { size, crc: view.getUint32(offset + 16, true) })
    offset = next
  }
  ensure(offset === end, 'Unexpected central directory content')
  ranges.sort((a, b) => a[0] - b[0])
  ensure(ranges.every((r, i) => i === 0 || r[0] >= ranges[i - 1][1]), 'Overlapping ZIP entries')
  return entries
}

export async function readZip(bytes: Uint8Array, allowed: (name: string) => boolean, maxFiles = 18, maxTotal?: number) {
  const sizes = inspectZip(bytes, allowed, maxFiles, maxTotal)
  const archive = await JSZip.loadAsync(bytes, { checkCRC32: false, createFolders: false })
  ensure(Object.keys(archive.files).length === sizes.size, 'ZIP library membership mismatch')
  const files = new Map<string, Uint8Array>()
  // Sequential decoding bounds peak memory; header budgets were checked before inflation.
  for (const [name, { size, crc }] of sizes) {
    const content = await new Promise<Uint8Array>((resolve, reject) => {
      const chunks: Uint8Array[] = []
      let length = 0
      // JSZip 3.10 exposes this streaming API at runtime but omits it from JSZipObject typings.
      const object = archive.file(name)! as unknown as { internalStream(type: 'uint8array'): JSZip.JSZipStreamHelper<Uint8Array> }
      const stream = object.internalStream('uint8array')
      stream.on('data', (chunk: Uint8Array) => {
        length += chunk.length
        if (length > size) { stream.pause(); reject(new Error(`Inflated entry exceeds declared size: ${name}`)); return }
        chunks.push(chunk)
      }).on('error', reject).on('end', () => {
        const out = new Uint8Array(length)
        let offset = 0
        for (const chunk of chunks) { out.set(chunk, offset); offset += chunk.length }
        resolve(out)
      }).resume()
    })
    ensure(content.byteLength === size, `Decompressed size mismatch: ${name}`)
    let checksum = 0xffffffff
    for (const byte of content) {
      checksum ^= byte
      for (let bit = 0; bit < 8; bit++) checksum = (checksum >>> 1) ^ (checksum & 1 ? 0xedb88320 : 0)
    }
    ensure(((checksum ^ 0xffffffff) >>> 0) === crc, `ZIP CRC mismatch: ${name}`)
    files.set(name, content)
  }
  return files
}

/** Native JSON.parse accepts duplicate keys. This bounded scanner rejects them first. */
export function strictJson(bytes: Uint8Array): unknown {
  const source = decode(bytes)
  let position = 0
  const space = () => { while (/\s/.test(source[position] ?? '') && position < source.length) position++ }
  function string(): string {
    const start = position++
    while (position < source.length) {
      if (source[position] === '\\') position += 2
      else if (source[position++] === '"') return JSON.parse(source.slice(start, position)) as string
    }
    throw new Error('Unterminated JSON string')
  }
  function value(depth: number) {
    ensure(depth < 60, 'JSON nesting exceeds limit')
    space()
    const c = source[position]
    if (c === '"') { string(); return }
    if (c === '{' || c === '[') {
      position++
      const close = c === '{' ? '}' : ']'
      const keys = new Set<string>()
      space()
      if (source[position] === close) { position++; return }
      for (;;) {
        space()
        if (c === '{') {
          ensure(source[position] === '"', 'Invalid JSON object key')
          const key = string()
          ensure(!keys.has(key) && !['__proto__', 'constructor', 'prototype'].includes(key), 'Duplicate or unsafe JSON key')
          keys.add(key); space(); ensure(source[position++] === ':', 'Invalid JSON separator')
        }
        value(depth + 1); space()
        if (source[position] === close) { position++; return }
        ensure(source[position++] === ',', 'Invalid JSON delimiter')
      }
    }
    const match = /^(?:true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?)/.exec(source.slice(position))
    ensure(match, 'Invalid JSON value (NaN and Infinity are forbidden)')
    position += match[0].length
  }
  value(0); space(); ensure(position === source.length, 'Trailing JSON content')
  return JSON.parse(source, (_key, value: unknown) => {
    ensure(typeof value !== 'number' || Number.isFinite(value), 'Non-finite JSON number')
    return value
  }) as unknown
}
