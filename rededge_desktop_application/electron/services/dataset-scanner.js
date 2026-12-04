import fs from 'fs/promises'
import fsSync from 'fs'
import path from 'path'

const RAW_BAND_REGEX = /^(.+?)_([1-5])\.(tif|tiff)$/i
const TIF_EXT_REGEX = /\.(tif|tiff)$/i

// Krasovsky 1940 ellipsoid parameters for WGS84 <-> GCJ-02
const PI = Math.PI
const AXIS = 6378245.0
const EE = 0.00669342162296594323

function outOfChina(lng, lat) {
  return lng < 72.004 || lng > 137.8347 || lat < 0.8293 || lat > 55.8271
}

function transformLat(x, y) {
  let ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x))
  ret += ((20.0 * Math.sin(6.0 * x * PI) + 20.0 * Math.sin(2.0 * x * PI)) * 2.0) / 3.0
  ret += ((20.0 * Math.sin(y * PI) + 40.0 * Math.sin((y / 3.0) * PI)) * 2.0) / 3.0
  ret += ((160.0 * Math.sin((y / 12.0) * PI) + 320 * Math.sin((y * PI) / 30.0)) * 2.0) / 3.0
  return ret
}

function transformLng(x, y) {
  let ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x))
  ret += ((20.0 * Math.sin(6.0 * x * PI) + 20.0 * Math.sin(2.0 * x * PI)) * 2.0) / 3.0
  ret += ((20.0 * Math.sin(x * PI) + 40.0 * Math.sin((x / 3.0) * PI)) * 2.0) / 3.0
  ret += ((150.0 * Math.sin((x / 12.0) * PI) + 300.0 * Math.sin((x / 30.0) * PI)) * 2.0) / 3.0
  return ret
}

export function wgs84ToGcj02(lng, lat) {
  if (!Number.isFinite(lng) || !Number.isFinite(lat)) return null
  if (outOfChina(lng, lat)) return [lng, lat]
  let dLat = transformLat(lng - 105.0, lat - 35.0)
  let dLng = transformLng(lng - 105.0, lat - 35.0)
  const radLat = (lat / 180.0) * PI
  let magic = Math.sin(radLat)
  magic = 1 - EE * magic * magic
  const sqrtMagic = Math.sqrt(magic)
  dLat = (dLat * 180.0) / (((AXIS * (1 - EE)) / (magic * sqrtMagic)) * PI)
  dLng = (dLng * 180.0) / ((AXIS / sqrtMagic) * Math.cos(radLat) * PI)
  return [Number((lng + dLng).toFixed(7)), Number((lat + dLat).toFixed(7))]
}

/**
 * Lightweight binary TIFF header & EXIF/GeoTIFF tag inspector.
 * Reads up to 256KB from file header/offsets without loading pixel arrays.
 */
export async function inspectTifHeader(filePath) {
  const info = {
    bandCount: 1,
    width: 0,
    height: 0,
    timestamp: null,
    dateOnly: null,
    wgs84: null,
    gcj02: null,
    hasGeoReference: false
  }

  let handle = null
  try {
    handle = await fs.open(filePath, 'r')
    const stat = await handle.stat()
    const fileSize = stat.size
    if (fileSize < 16) return info

    const readChunk = async (offset, length) => {
      if (offset < 0 || offset >= fileSize) return null
      const safeLen = Math.min(length, fileSize - offset)
      if (safeLen <= 0) return null
      const buf = Buffer.alloc(safeLen)
      const { bytesRead } = await handle.read(buf, 0, safeLen, offset)
      return bytesRead > 0 ? buf.subarray(0, bytesRead) : null
    }

    const head = await readChunk(0, 16)
    if (!head || head.length < 8) return info

    const byteOrder = head.toString('ascii', 0, 2)
    if (byteOrder !== 'II' && byteOrder !== 'MM') return info
    const le = byteOrder === 'II'

    const u16 = (buf, off) => (le ? buf.readUInt16LE(off) : buf.readUInt16BE(off))
    const u32 = (buf, off) => (le ? buf.readUInt32LE(off) : buf.readUInt32BE(off))

    const magic = u16(head, 2)
    if (magic !== 42) return info

    let ifdOffset = u32(head, 4)
    let pageCount = 0
    let maxSamplesPerPixel = 1
    let exifIfdOffset = 0
    let gpsIfdOffset = 0

    const readAscii = async (type, count, valueOffsetBuf) => {
      if (count <= 0 || count > 256) return null
      if (count <= 4) {
        return valueOffsetBuf.toString('ascii', 0, count).replace(/\0+$/, '').trim()
      }
      const ptr = u32(valueOffsetBuf, 0)
      const strBuf = await readChunk(ptr, count)
      if (!strBuf) return null
      return strBuf.toString('ascii').replace(/\0+$/, '').trim()
    }

    const readRationals = async (count, valueOffsetBuf) => {
      if (count <= 0 || count > 16) return null
      const ptr = u32(valueOffsetBuf, 0)
      const rBuf = await readChunk(ptr, count * 8)
      if (!rBuf || rBuf.length < count * 8) return null
      const vals = []
      for (let i = 0; i < count; i++) {
        const num = u32(rBuf, i * 8)
        const den = u32(rBuf, i * 8 + 4)
        vals.push(den !== 0 ? num / den : 0)
      }
      return vals
    }

    while (ifdOffset > 0 && ifdOffset < fileSize && pageCount < 16) {
      const cntBuf = await readChunk(ifdOffset, 2)
      if (!cntBuf || cntBuf.length < 2) break
      const entryCount = u16(cntBuf, 0)
      if (entryCount === 0 || entryCount > 512) break

      const entriesBuf = await readChunk(ifdOffset + 2, entryCount * 12 + 4)
      if (!entriesBuf || entriesBuf.length < entryCount * 12) break

      pageCount += 1

      for (let i = 0; i < entryCount; i++) {
        const base = i * 12
        const tag = u16(entriesBuf, base)
        const type = u16(entriesBuf, base + 2)
        const count = u32(entriesBuf, base + 4)
        const valSlice = entriesBuf.subarray(base + 8, base + 12)

        const readScalarInt = () => {
          if (type === 3) return u16(valSlice, 0)
          if (type === 4) return u32(valSlice, 0)
          return u16(valSlice, 0)
        }

        if (pageCount === 1) {
          if (tag === 256) info.width = readScalarInt()
          else if (tag === 257) info.height = readScalarInt()
          else if (tag === 277) maxSamplesPerPixel = Math.max(maxSamplesPerPixel, readScalarInt())
          else if (tag === 306 && !info.timestamp) {
            const dt = await readAscii(type, count, valSlice)
            if (dt) info.timestamp = normalizeExifDate(dt)
          } else if (tag === 34665) {
            exifIfdOffset = u32(valSlice, 0)
          } else if (tag === 34853) {
            gpsIfdOffset = u32(valSlice, 0)
          } else if (tag === 33550 || tag === 34264) {
            // ModelPixelScaleTag or ModelTransformationTag indicates GeoTIFF transform
            info.hasGeoReference = true
          }
        }
      }

      if (entriesBuf.length >= entryCount * 12 + 4) {
        ifdOffset = u32(entriesBuf, entryCount * 12)
      } else {
        break
      }
    }

    info.bandCount = Math.max(maxSamplesPerPixel, pageCount)

    // Parse ExifIFD for DateTimeOriginal (tag 36867)
    if (exifIfdOffset > 0 && exifIfdOffset < fileSize) {
      const cntBuf = await readChunk(exifIfdOffset, 2)
      if (cntBuf && cntBuf.length === 2) {
        const entryCount = Math.min(u16(cntBuf, 0), 256)
        const entriesBuf = await readChunk(exifIfdOffset + 2, entryCount * 12)
        if (entriesBuf && entriesBuf.length >= entryCount * 12) {
          for (let i = 0; i < entryCount; i++) {
            const base = i * 12
            const tag = u16(entriesBuf, base)
            const type = u16(entriesBuf, base + 2)
            const count = u32(entriesBuf, base + 4)
            const valSlice = entriesBuf.subarray(base + 8, base + 12)
            if (tag === 36867) {
              const dt = await readAscii(type, count, valSlice)
              if (dt) info.timestamp = normalizeExifDate(dt)
            }
          }
        }
      }
    }

    // Parse GPSIFD (tag 34853)
    if (gpsIfdOffset > 0 && gpsIfdOffset < fileSize) {
      const cntBuf = await readChunk(gpsIfdOffset, 2)
      if (cntBuf && cntBuf.length === 2) {
        const entryCount = Math.min(u16(cntBuf, 0), 128)
        const entriesBuf = await readChunk(gpsIfdOffset + 2, entryCount * 12)
        if (entriesBuf && entriesBuf.length >= entryCount * 12) {
          let latRef = 'N'
          let lonRef = 'E'
          let latDms = null
          let lonDms = null

          for (let i = 0; i < entryCount; i++) {
            const base = i * 12
            const tag = u16(entriesBuf, base)
            const type = u16(entriesBuf, base + 2)
            const count = u32(entriesBuf, base + 4)
            const valSlice = entriesBuf.subarray(base + 8, base + 12)

            if (tag === 1) {
              const s = await readAscii(type, count, valSlice)
              if (s) latRef = s.toUpperCase()
            } else if (tag === 2 && count === 3) {
              latDms = await readRationals(3, valSlice)
            } else if (tag === 3) {
              const s = await readAscii(type, count, valSlice)
              if (s) lonRef = s.toUpperCase()
            } else if (tag === 4 && count === 3) {
              lonDms = await readRationals(3, valSlice)
            }
          }

          if (latDms && lonDms) {
            let lat = latDms[0] + latDms[1] / 60.0 + latDms[2] / 3600.0
            let lng = lonDms[0] + lonDms[1] / 60.0 + lonDms[2] / 3600.0
            if (latRef.startsWith('S')) lat = -lat
            if (lonRef.startsWith('W')) lng = -lng
            if (Math.abs(lat) > 0.0001 && Math.abs(lng) > 0.0001 && Math.abs(lat) <= 90 && Math.abs(lng) <= 180) {
              info.wgs84 = [Number(lng.toFixed(7)), Number(lat.toFixed(7))]
              info.gcj02 = wgs84ToGcj02(lng, lat)
            }
          }
        }
      }
    }

    if (!info.timestamp) {
      // Fallback: parse YYYYMMDD from filename or mtime
      const baseName = path.basename(filePath)
      const fnMatch = baseName.match(/(20\d{2})[-_]?([01]\d)[-_]?([0-3]\d)/)
      if (fnMatch) {
        info.dateOnly = `${fnMatch[1]}-${fnMatch[2]}-${fnMatch[3]}`
      } else if (stat.mtime) {
        info.dateOnly = stat.mtime.toISOString().slice(0, 10)
      }
    } else {
      info.dateOnly = info.timestamp.slice(0, 10)
    }
  } catch {
    // Ignore header parse errors safely
  } finally {
    if (handle) {
      await handle.close().catch(() => {})
    }
  }

  return info
}

function normalizeExifDate(raw) {
  if (!raw) return null
  // Convert "2026:01:28 10:09:08" -> "2026-01-28T10:09:08"
  const m = raw.match(/^(\d{4})[:\-](\d{2})[:\-](\d{2})\s+(\d{2}:\d{2}:\d{2})/)
  if (m) return `${m[1]}-${m[2]}-${m[3]}T${m[4]}`
  const d = raw.match(/^(\d{4})[:\-](\d{2})[:\-](\d{2})/)
  if (d) return `${d[1]}-${d[2]}-${d[3]}`
  return null
}

async function collectTifFiles(targetPath, maxDepth = 2) {
  const files = []
  async function walk(currentPath, depth) {
    let entries = []
    try {
      entries = await fs.readdir(currentPath, { withFileTypes: true })
    } catch {
      return
    }
    const subDirs = []
    for (const entry of entries) {
      const fullPath = path.join(currentPath, entry.name)
      if (entry.isFile() && TIF_EXT_REGEX.test(entry.name)) {
        try {
          const st = await fs.stat(fullPath)
          files.push({ fullPath, name: entry.name, size: st.size, mtime: st.mtime })
        } catch {
          // ignore
        }
      } else if (entry.isDirectory() && depth < maxDepth && !entry.name.startsWith('.') && entry.name !== 'thumbnails') {
        subDirs.push(fullPath)
      }
    }
    // Only recurse into subdirectories if top directory has no TIFs or subdirectories represent camera sets (e.g. 0000SET/000)
    if (depth < maxDepth) {
      for (const d of subDirs) {
        await walk(d, depth + 1)
      }
    }
  }

  const stat = await fs.stat(targetPath)
  if (stat.isFile()) {
    if (TIF_EXT_REGEX.test(targetPath)) {
      files.push({ fullPath: targetPath, name: path.basename(targetPath), size: stat.size, mtime: stat.mtime })
    }
    return { isDirectory: false, files }
  }

  await walk(targetPath, 0)
  return { isDirectory: true, files }
}

/**
 * Fast pure-Node scanner for a dataset directory or single TIF file.
 */
export async function scanLocalDataset(targetPath) {
  if (!targetPath || !fsSync.existsSync(targetPath)) {
    throw new Error(`路径不存在: ${targetPath}`)
  }

  const { isDirectory, files } = await collectTifFiles(targetPath, 2)
  files.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }))

  const rawGroups = new Map() // groupKey -> { id, dir, bands: Map(bandNum -> fileObj) }
  const otherTifs = []
  let totalBytes = 0

  for (const f of files) {
    totalBytes += f.size
    const m = f.name.match(RAW_BAND_REGEX)
    if (m) {
      const prefix = m[1]
      const bandIdx = Number(m[2])
      const dir = path.dirname(f.fullPath)
      const groupKey = `${dir}::${prefix}`
      if (!rawGroups.has(groupKey)) {
        rawGroups.set(groupKey, { id: prefix, dir, bands: new Map() })
      }
      rawGroups.get(groupKey).bands.set(bandIdx, f)
    } else {
      otherTifs.push(f)
    }
  }

  const items = []
  let rawCaptureCount = 0
  let stackedTifCount = 0
  let orthomosaicCount = 0
  let hasGeoReference = false
  let hasGpsExif = false
  const dates = []
  const gcjPoints = []

  // Process complete 5-band raw captures (inspect up to 120 headers in detail for speed)
  let inspectedCount = 0
  for (const group of rawGroups.values()) {
    if (group.bands.size === 5) {
      rawCaptureCount += 1
      const bandPaths = [1, 2, 3, 4, 5].map(b => group.bands.get(b).fullPath)
      const sizeBytes = [1, 2, 3, 4, 5].reduce((acc, b) => acc + (group.bands.get(b)?.size || 0), 0)
      let meta = { timestamp: null, dateOnly: null, wgs84: null, gcj02: null, hasGeoReference: false }
      if (inspectedCount < 200) {
        meta = await inspectTifHeader(bandPaths[0])
        inspectedCount += 1
      }
      if (meta.dateOnly) dates.push(meta.dateOnly)
      if (meta.gcj02) {
        hasGpsExif = true
        gcjPoints.push(meta.gcj02)
      }
      if (items.length < 300) {
        items.push({
          id: group.id,
          kind: 'raw_capture',
          primaryPath: bandPaths[0],
          bandPaths,
          bandCount: 5,
          timestamp: meta.timestamp,
          dateOnly: meta.dateOnly,
          wgs84: meta.wgs84,
          gcj02: meta.gcj02,
          hasGeoReference: false,
          sizeBytes
        })
      }
    }
  }

  // Process non-raw TIFs (stacked 5-band TIFs, orthomosaics, or single-band index outputs)
  for (const f of otherTifs) {
    const meta = inspectedCount < 300 ? await inspectTifHeader(f.fullPath) : { bandCount: 5 }
    inspectedCount += 1
    if (meta.dateOnly) dates.push(meta.dateOnly)
    if (meta.gcj02) {
      hasGpsExif = true
      gcjPoints.push(meta.gcj02)
    }
    if (meta.hasGeoReference) {
      hasGeoReference = true
    }

    const isFiveBand = meta.bandCount >= 5
    if (isFiveBand) {
      stackedTifCount += 1
      if (meta.hasGeoReference) orthomosaicCount += 1
    }

    if (items.length < 300) {
      items.push({
        id: f.name.replace(TIF_EXT_REGEX, ''),
        kind: isFiveBand ? (meta.hasGeoReference ? 'orthomosaic' : 'stacked_tif') : 'single_band_tif',
        primaryPath: f.fullPath,
        bandPaths: [f.fullPath],
        bandCount: meta.bandCount,
        width: meta.width,
        height: meta.height,
        timestamp: meta.timestamp,
        dateOnly: meta.dateOnly,
        wgs84: meta.wgs84,
        gcj02: meta.gcj02,
        hasGeoReference: Boolean(meta.hasGeoReference),
        sizeBytes: f.size
      })
    }
  }

  // Compute GPS bounds in GCJ-02
  let gpsBounds = null
  if (gcjPoints.length > 0) {
    let minLng = Infinity, maxLng = -Infinity, minLat = Infinity, maxLat = -Infinity
    for (const [lng, lat] of gcjPoints) {
      if (lng < minLng) minLng = lng
      if (lng > maxLng) maxLng = lng
      if (lat < minLat) minLat = lat
      if (lat > maxLat) maxLat = lat
    }
    gpsBounds = {
      minLng,
      maxLng,
      minLat,
      maxLat,
      center: [Number(((minLng + maxLng) / 2).toFixed(7)), Number(((minLat + maxLat) / 2).toFixed(7))]
    }
  }

  // Determine dataset kind
  let suggestedType = 'raw'
  if (orthomosaicCount > 0 && rawCaptureCount === 0) {
    suggestedType = 'orthomosaic'
  } else if (stackedTifCount > 0 && rawCaptureCount === 0) {
    suggestedType = 'aligned'
  } else if (rawCaptureCount > 0) {
    suggestedType = 'raw'
  }

  const acquisitionDate = dates.length > 0 ? dates.sort()[0] : new Date().toISOString().slice(0, 10)

  return {
    isDirectory,
    directoryPath: isDirectory ? targetPath : path.dirname(targetPath),
    targetPath,
    suggestedType,
    rawCaptureCount,
    stackedTifCount,
    totalTifFiles: files.length,
    captureCount: rawCaptureCount > 0 ? rawCaptureCount : stackedTifCount,
    totalBytes,
    acquisitionDate,
    hasGeoReference,
    hasGpsExif,
    gpsBounds,
    items
  }
}

export function pointInPolygon(point, polygon) {
  if (!point || !Array.isArray(polygon) || polygon.length < 3) return false
  const [x, y] = point
  let inside = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i][0], yi = polygon[i][1]
    const xj = polygon[j][0], yj = polygon[j][1]
    const intersect = ((yi > y) !== (yj > y)) && (x < ((xj - xi) * (y - yi)) / ((yj - yi) || 1e-12) + xi)
    if (intersect) inside = !inside
  }
  return inside
}
