import { useEffect, useRef } from 'react'

/** Lightweight responsive canvas adaptations of the React Bits dot and shape grids. */
function InteractiveGrid({ mode, interactive = true }: { mode: 'dots' | 'shapes'; interactive?: boolean }) {
 const canvasRef = useRef<HTMLCanvasElement>(null)
 useEffect(() => {
  const canvas = canvasRef.current
  const parent = canvas?.parentElement
  const context = canvas?.getContext('2d')
  if (!canvas || !parent || !context) return
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const pointer = { x: -1000, y: -1000, px: -1000, py: -1000, power: 0, inside: false }
  const shocks: Array<{ x: number; y: number; start: number }> = []
  let width = 1, height = 1, ratio = 1, frame = 0, previous = 0, introStart = performance.now()

  const resize = () => {
   const box = parent.getBoundingClientRect()
   width = Math.max(1, box.width); height = Math.max(1, box.height)
   ratio = Math.min(window.devicePixelRatio || 1, 2)
   canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio)
   canvas.style.width = `${width}px`; canvas.style.height = `${height}px`
   wake()
  }
  const onMove = (event: PointerEvent) => {
   const box = parent.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top
   pointer.inside = x >= 0 && y >= 0 && x <= width && y <= height
   if (pointer.inside) { pointer.x = x; pointer.y = y; pointer.power = 1; wake() }
  }
  const onDown = (event: PointerEvent) => {
   const box = parent.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top
   if (x >= 0 && y >= 0 && x <= width && y <= height) { shocks.push({ x, y, start: performance.now() }); if (shocks.length > 3) shocks.shift(); wake() }
  }
  const draw = (now: number) => {
   context.setTransform(ratio, 0, 0, ratio, 0, 0); context.clearRect(0, 0, width, height)
   const stepX = mode === 'dots' ? 19 : 44
   const stepY = stepX
   const dot = mode === 'dots' ? 1.15 : 0
   const elapsed = now - introStart
   const intro = reduced ? 1 : Math.min(1, elapsed / 800)
   const alphaBase = (mode === 'dots' ? .43 : .20) * intro
   context.lineWidth = 1
   for (let y = stepY / 2; y < height + stepY; y += stepY) for (let x = stepX / 2; x < width + stepX; x += stepX) {
    const phase = mode === 'shapes' && interactive && !reduced ? now * .000035 : 0
    const gx = x + Math.sin(phase + y * .006) * (mode === 'shapes' ? 1.7 : 0)
    const gy = y + Math.cos(phase + x * .006) * (mode === 'shapes' ? 1.7 : 0)
    const dx = gx - pointer.px, dy = gy - pointer.py, distance = Math.hypot(dx, dy)
    const influence = pointer.power * Math.max(0, 1 - distance / (mode === 'dots' ? 145 : 190))
    const active = influence > 0
    let ripple = 0
    for (const shock of shocks) { const radius = ((now - shock.start) / 850) * 300; ripple = Math.max(ripple, Math.max(0, 1 - Math.abs(Math.hypot(gx-shock.x,gy-shock.y)-radius)/22) * (1-(now-shock.start)/850)) }
    if (mode === 'dots') {
     const push = active && distance > 0 ? influence * 5 : 0
     const radius = dot + influence * 1.1 + ripple * .6
     context.beginPath(); context.arc(gx + (distance ? dx/distance*push : 0), gy + (distance ? dy/distance*push : 0), radius, 0, Math.PI*2)
     context.fillStyle = active || ripple ? `rgba(232,74,39,${Math.min(.9,.46+influence*.42+ripple*.35)})` : `rgba(255,138,91,${alphaBase})`; context.fill()
    } else {
     const size = 12 + influence * 4, angle = .12 + influence * .15
     context.save(); context.translate(gx,gy); context.rotate(angle)
     context.strokeStyle = active || ripple ? `rgba(232,74,39,${Math.min(.8,.18+influence*.48+ripple*.2)})` : `rgba(255,138,91,${alphaBase})`
     context.fillStyle = `rgba(255,138,91,${influence*.10})`; context.lineWidth = 1
     context.beginPath(); context.rect(-size/2,-size/2,size,size); context.fill(); context.stroke(); context.restore()
    }
   }
   for (let i=shocks.length-1;i>=0;i--) if (now-shocks[i].start>850) shocks.splice(i,1)
  }
  const tick = (now: number) => {
   frame = 0; const dt = previous ? Math.min(.05,(now-previous)/1000) : .016; previous=now
   const ease = 1 - Math.exp(-dt*16); pointer.px += (pointer.x-pointer.px)*ease; pointer.py += (pointer.y-pointer.py)*ease
   pointer.power *= Math.exp(-dt*4.5)
   draw(now)
   if ((!reduced && elapsedActive(now)) || pointer.power>.012 || shocks.length) frame=requestAnimationFrame(tick)
  }
  const elapsedActive = (now: number) => interactive && !reduced && now-introStart<800
  function wake() { if (!frame) frame=requestAnimationFrame(tick) }
  const observer = new ResizeObserver(resize); observer.observe(parent)
  if (interactive) { window.addEventListener('pointermove',onMove,{passive:true}); window.addEventListener('pointerdown',onDown,{passive:true}) }
  resize(); wake()
  return () => { cancelAnimationFrame(frame); observer.disconnect(); window.removeEventListener('pointermove',onMove); window.removeEventListener('pointerdown',onDown) }
 }, [mode,interactive])
 return <canvas ref={canvasRef} className={`interactive-grid interactive-grid-${mode}`} aria-hidden="true" />
}

export function DotGrid() { return <InteractiveGrid mode="dots"/> }
export function ShapeGrid({ interactive = true }: { interactive?: boolean }) { return <InteractiveGrid mode="shapes" interactive={interactive}/> }
