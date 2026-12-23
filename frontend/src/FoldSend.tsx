import { useEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'motion/react'
import './FoldSend.css'

type Props = { onSend: () => Promise<unknown>; onError?: (error: unknown) => void; label: string; pendingLabel?: string; successLabel?: string; retryLabel?: string; disabled?: boolean; className?: string }
const pause = (ms: number) => new Promise<void>(resolve => window.setTimeout(resolve, ms))

export default function FoldSend({ onSend, onError, label, pendingLabel = 'Generating', successLabel = 'Generated', retryLabel = 'Try again', disabled = false, className = '' }: Props) {
  const reduce = useReducedMotion(), [stage, setStage] = useState<'ready'|'fold'|'wait'|'fly'|'done'|'error'>('ready')
  const lock = useRef(false), resetTimer = useRef<number | null>(null), version = useRef(0)
  useEffect(() => () => { version.current++; if (resetTimer.current !== null) window.clearTimeout(resetTimer.current) }, [])
  const pending = stage === 'fold' || stage === 'wait' || stage === 'fly'
  const send = async () => {
    if (disabled || lock.current) return
    lock.current = true
    const token = ++version.current
    setStage('fold')
    try {
      await Promise.all([onSend(), pause(reduce ? 0 : 420)])
      if (token !== version.current) return
      setStage('fly')
      await pause(reduce ? 0 : 520)
      if (token !== version.current) return
      setStage('done')
      resetTimer.current = window.setTimeout(() => { setStage('ready'); lock.current = false }, 1700)
    } catch (error) {
      if (token !== version.current) return
      setStage('error')
      lock.current = false
      onError?.(error)
    }
  }
  const shown = stage === 'done' ? successLabel : stage === 'error' ? retryLabel : pending ? pendingLabel : label
  return <motion.button type="button" className={`fold-send${className ? ` ${className}` : ''}`} data-state={stage} disabled={disabled || pending || stage === 'done'} aria-label={shown} aria-busy={pending} onClick={send} whileTap={disabled || pending || reduce ? undefined : { scale: .975 }} transition={{ scale: { type: 'spring', stiffness: 500, damping: 28 } }}>
    <span className="fold-send__surface" />
    <span className="fold-send__content" aria-hidden="true">
      <motion.span className="fold-send__icon" animate={stage === 'fold' ? { rotate: [0,-14,0], scale: [1,.84,1] } : stage === 'fly' ? { x: [0,10,90], y: [0,-8,-70], rotate: [0,-12,-40], opacity: [1,1,0] } : { x: 0, y: 0, rotate: 0, scale: 1, opacity: 1 }} transition={{ duration: stage === 'fly' ? .52 : reduce ? 0 : .42, ease: 'easeInOut' }}>
        {stage === 'done' ? <svg viewBox="0 0 24 24"><path d="m5 12 4.5 4.5L19 7"/></svg> : stage === 'error' ? <svg viewBox="0 0 24 24"><path d="M12 8v5m0 3h.01M10.3 3.8 2.9 17a2 2 0 0 0 1.8 3h14.6a2 2 0 0 0 1.8-3l-7.4-13.2a2 2 0 0 0-3.4 0Z"/></svg> : <svg viewBox="0 0 32 32"><path d="M3 14 29 3l-8 26-5-11-13-4Z"/><path d="m16 18 13-15"/></svg>}
      </motion.span>
      <motion.span className="fold-send__label" animate={{ opacity: pending ? .72 : 1, x: pending ? -3 : 0 }} transition={{ duration: reduce ? 0 : .18 }}>{shown}</motion.span>
    </span>
    <span className="fold-send__sr" role="status">{pending ? pendingLabel : stage === 'done' ? successLabel : stage === 'error' ? 'Generation failed' : ''}</span>
  </motion.button>
}
