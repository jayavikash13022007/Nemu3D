export type Point = { x: number; y: number }
export type Tool = 'pan' | 'select' | 'distance' | 'angle' | 'rectangle' | 'ellipse' | 'polyline' | 'freehand' | 'arrow' | 'text' | 'calibration'
export type AnnotationType = Exclude<Tool, 'pan' | 'select' | 'calibration'>
export type Annotation = {
  id: string; type: AnnotationType; points: Point[]; text?: string
  color: string; thickness: number; textSize?: number; fontFamily?: string; bold?: boolean; italic?: boolean
  underline?: boolean; textAlign?: 'left'|'center'|'right'; lineOpacity?: number; textOpacity?: number
  labelColor?: string; labelOpacity?: number; labelFontFamily?: string; labelFontSize?: number
  labelBold?: boolean; labelItalic?: boolean; labelUnderline?: boolean
  markerSize?: number; markerFillOpacity?: number; markerBorderOpacity?: number
  backgroundColor?: string; backgroundOpacity?: number; borderColor?: string; borderWidth?: number; borderOpacity?: number
  fillColor?: string; fillOpacity?: number; visible?: boolean
  lineStyle?: 'solid'|'dashed'|'dotted'|'dashdot'|'longdash'; markerShape?: 'circle'|'square'|'diamond'|'cross'|'triangle'|'star'|'plus'|'x'
  markerColor?: string; markerBorderColor?: string; markerBorderWidth?: number
  labelBackgroundColor?: string; labelBackgroundOpacity?: number; labelBorderColor?: string; labelBorderOpacity?: number; labelBorderWidth?: number
}
export type AnnotationStyle = Omit<Annotation, 'id'|'type'|'points'|'text'>
export type Calibration = { rowMm: number | null; columnMm: number | null; source: string; warning: string; units: string }

export function dicomCalibration(meta: Record<string, unknown> | null): Calibration {
  const value = (key: string) => String(meta?.[key] ?? '').trim()
  const pair = (raw: string): [number, number] | null => {
    const parts = raw.replace(/[\[\]()]/g,'').split(/[\\,]/).map(x => Number(x.trim()))
    return parts.length === 2 && parts[0] > 0 && parts[1] > 0 && parts.every(Number.isFinite) ? [parts[0], parts[1]] : null
  }
  const patient = pair(value('pixelSpacing'))
  if (patient) return { rowMm: patient[0], columnMm: patient[1], source: 'Pixel Spacing (0028,0030)', warning: 'Patient-plane calibration reported in DICOM; X-ray magnification and acquisition geometry can still affect accuracy.', units: 'mm' }
  const imager = pair(value('imagerPixelSpacing'))
  if (imager) return { rowMm: null, columnMm: null, source: 'Imager Pixel Spacing (0018,1164) only', warning: 'Physical calibration unavailable – measurements displayed in pixels. Imager spacing describes detector spacing and is not patient-plane calibration.', units: 'px' }
  const scanned = pair(value('nominalScannedPixelSpacing'))
  if (scanned) return { rowMm: null, columnMm: null, source: 'Nominal Scanned Pixel Spacing (0018,2010) only', warning: 'Physical calibration unavailable – measurements displayed in pixels. Scanned spacing alone does not establish patient-plane scale.', units: 'px' }
  const aspect = pair(value('pixelAspectRatio'))
  const suffix = aspect ? ` Pixel Aspect Ratio ${aspect[0]}\\${aspect[1]} gives relative proportions but no physical scale.` : ''
  return { rowMm: null, columnMm: null, source: 'No physical spacing tag', warning: `Physical calibration unavailable – measurements displayed in pixels.${suffix}`, units: 'px' }
}

const dist = (a: Point, b: Point, c: Calibration) => Math.hypot((b.x-a.x)*(c.columnMm ?? 1), (b.y-a.y)*(c.rowMm ?? 1))
const angleAt = (a: Point, v: Point, b: Point, c: Calibration) => {
  const u = { x: (a.x-v.x)*(c.columnMm ?? 1), y: (a.y-v.y)*(c.rowMm ?? 1) }
  const w = { x: (b.x-v.x)*(c.columnMm ?? 1), y: (b.y-v.y)*(c.rowMm ?? 1) }
  const denom = Math.hypot(u.x,u.y)*Math.hypot(w.x,w.y)
  return denom ? Math.acos(Math.max(-1,Math.min(1,(u.x*w.x+u.y*w.y)/denom)))*180/Math.PI : 0
}
const unitLen = (v: number, units: string) => units === 'mm' ? `${v >= 10 ? (v/10).toFixed(2)+' cm' : v.toFixed(2)+' mm'}` : `${v.toFixed(1)} px`
const unitArea = (v: number, units: string) => units === 'mm' ? `${v.toFixed(2)} mm²` : `${v.toFixed(1)} px²`

export function measurementResult(a: Annotation, c: Calibration): string {
  const p = a.points
  if (a.type === 'distance' && p.length >= 2) return unitLen(dist(p[0],p[1],c),c.units)
  if (a.type === 'angle' && p.length >= 3) return `${angleAt(p[0],p[1],p[2],c).toFixed(1)}°`
  if ((a.type === 'rectangle' || a.type === 'ellipse') && p.length >= 2) {
    const dx = Math.abs(p[1].x-p[0].x), dy = Math.abs(p[1].y-p[0].y)
    const x = dx*(c.columnMm ?? 1), y = dy*(c.rowMm ?? 1)
    if (a.type === 'rectangle') return `${unitLen(x,c.units)} × ${unitLen(y,c.units)} · ${unitArea(x*y,c.units)}`
    const major = Math.max(x,y), minor = Math.min(x,y)
    return `${unitLen(major,c.units)} × ${unitLen(minor,c.units)} · ${unitArea(Math.PI*x*y/4,c.units)}`
  }
  if (a.type === 'polyline' && p.length > 1) return `${unitLen(p.slice(1).reduce((s,v,i)=>s+dist(p[i],v,c),0),c.units)} path`
  if (a.type === 'arrow' && p.length >= 2) return unitLen(dist(p[0],p[1],c),c.units)
  if (a.type === 'freehand' && p.length > 1) return `${unitLen(p.slice(1).reduce((s,v,i)=>s+dist(p[i],v,c),0),c.units)} path`
  return a.text || ''
}

export function measurementUnits(a: Annotation, c: Calibration): string {
  if (a.type === 'angle') return 'deg'
  if (a.type === 'rectangle' || a.type === 'ellipse') return c.units === 'mm' ? 'mm x mm; mm2' : 'px x px; px2'
  if (a.type === 'text') return ''
  if (a.type === 'arrow' && a.points.length >= 2) return c.units === 'mm' && dist(a.points[0],a.points[1],c) >= 10 ? 'cm' : c.units
  return c.units === 'mm' && a.type === 'distance' && a.points.length >= 2 && dist(a.points[0],a.points[1],c) >= 10 ? 'cm' : c.units
}

export function measurementCsv(annotations: Annotation[], c: Calibration): string {
  const quote = (s: string) => `"${s.replaceAll('"','""')}"`
  return ['id,type,result,units,coordinates,calibration_source,row_mm_per_pixel,column_mm_per_pixel', ...annotations.map(a => [a.id,a.type,measurementResult(a,c),measurementUnits(a,c),JSON.stringify(a.points),c.source,c.rowMm??'',c.columnMm??''].map(x=>quote(String(x))).join(','))].join('\r\n')
}
