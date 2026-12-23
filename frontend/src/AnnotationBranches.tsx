import { useState } from 'react'
import { ArrowUpRight, ChevronDown, Circle, Eye, EyeOff, Pencil, RectangleHorizontal, Ruler, Spline, Trash2, TriangleRight, Type } from 'lucide-react'
import type { Annotation, Calibration } from './measurements'
import { measurementResult } from './measurements'

type Props = { annotations: Annotation[]; calibration: Calibration; selected: string; onSelect: (id: string) => void; onVisibility: (id: string) => void; onEditText: (id: string) => void; onDelete: (id: string) => void }
const groups = [
  { label: 'Measurements', types: ['distance','angle','polyline'] as const },
  { label: 'Regions', types: ['rectangle','ellipse'] as const },
  { label: 'Drawings', types: ['freehand','arrow','text'] as const }
]
const kinds: Record<Annotation['type'], { label: string; Icon: typeof Ruler }> = {
  distance: { label: 'Distance', Icon: Ruler }, angle: { label: 'Angle', Icon: TriangleRight }, polyline: { label: 'Polyline', Icon: Spline },
  rectangle: { label: 'Rectangle ROI', Icon: RectangleHorizontal }, ellipse: { label: 'Ellipse ROI', Icon: Circle },
  freehand: { label: 'Freehand', Icon: Pencil }, arrow: { label: 'Arrow', Icon: ArrowUpRight }, text: { label: 'Text box', Icon: Type }
}

export default function AnnotationBranches({ annotations, calibration, selected, onSelect, onVisibility, onEditText, onDelete }: Props) {
  const [open, setOpen] = useState(() => new Set(groups.map(group => group.label)))
  const toggle = (label: string) => setOpen(current => { const next = new Set(current); if (next.has(label)) next.delete(label); else next.add(label); return next })
  const visibleGroups = groups.map(group => ({ ...group, items: annotations.filter(item => (group.types as readonly string[]).includes(item.type)) })).filter(group => group.items.length)
  return <nav className="annotation-branches" aria-label="Annotations by type">
    {visibleGroups.length ? visibleGroups.map(group => {
      const expanded = open.has(group.label)
      return <section className="annotation-branch" key={group.label} data-open={expanded ? '' : undefined}>
        <button className="annotation-branch-head" aria-expanded={expanded} onClick={() => toggle(group.label)}><span>{group.label}</span><small>{group.items.length}</small><ChevronDown size={14}/></button>
        <div className="annotation-branch-fold" aria-hidden={!expanded}><div className="annotation-branch-items">
          {group.items.map(item => { const { label, Icon } = kinds[item.type]; const value = item.type === 'text' ? (item.text || 'Text annotation') : measurementResult(item, calibration)
            return <div className={'annotation-branch-item '+(selected === item.id ? 'selected' : '')} key={item.id}>
              <button className="annotation-branch-main" onClick={() => onSelect(item.id)} aria-current={selected === item.id ? 'true' : undefined}><Icon size={14}/><span>{label}</span><strong>{value}</strong></button>
              <div className="annotation-branch-actions"><button title={item.visible === false ? 'Show annotation' : 'Hide annotation'} aria-label={item.visible === false ? 'Show annotation' : 'Hide annotation'} onClick={() => onVisibility(item.id)}>{item.visible === false ? <EyeOff size={13}/> : <Eye size={13}/>}</button>{item.type === 'text' && <button title="Edit text" aria-label="Edit text" onClick={() => onEditText(item.id)}><Type size={13}/></button>}<button title="Delete annotation" aria-label="Delete annotation" onClick={() => onDelete(item.id)}><Trash2 size={13}/></button></div>
            </div>
          })}
        </div></div>
      </section>
    }) : <div className="annotation-empty">No annotations yet. Choose a tool and draw on the X-ray.</div>}
  </nav>
}
