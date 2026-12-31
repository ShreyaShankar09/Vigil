import kits from '@/lib/data/kits.json'
import referenceColors from '@/lib/data/reference_colors.json'

interface KitDefinition {
  reagent_id: string
  classes: string[]
}

interface ReferenceColor {
  reagent: string
  analyte: string
  group: string
  kind: 'drug_or_pharmaceutical' | 'confounder'
}

const definitions = kits as Record<string, KitDefinition>
const references = referenceColors as ReferenceColor[]
const CONTROL_CLASSES = new Set(['no_reaction', 'partial', 'unreadable'])

export function supportedSubstancesForReagent(reagent: string): string[] {
  const entry = Object.entries(definitions).find(([name, definition]) =>
    name === reagent || definition.reagent_id === reagent,
  )
  if (!entry) return []
  const [reagentName, definition] = entry
  return definition.classes.filter((label) =>
    !CONTROL_CLASSES.has(label)
    && references.some((reference) =>
      reference.reagent === reagentName
      && reference.analyte === label
      && reference.kind === 'drug_or_pharmaceutical',
    ),
  )
}

export function formatSubstanceLabel(substance: string): string {
  const acronyms = new Set(['lsd', 'mdma', 'thc'])
  return substance.split('_').map((word, index) => {
    if (word === 'd' && index === 0) return 'D-'
    if (acronyms.has(word)) return word.toUpperCase()
    return word.charAt(0).toUpperCase() + word.slice(1)
  }).join(' ').replace(/^D- /, 'D-')
}

export function presumptiveInterpretation(reagent: string, predictedClass: string): {
  reagentId: string
  presumptiveGroup: string | null
  candidates: string[]
} {
  const entry = Object.entries(definitions).find(([name, definition]) =>
    name === reagent || definition.reagent_id === reagent,
  )
  if (!entry) throw new Error(`Unknown reagent in presumptive interpretation: ${reagent}`)
  const [reagentName, definition] = entry
  if (!definition.classes.includes(predictedClass)) {
    throw new Error(`Unknown class for reagent ${reagentName}: ${predictedClass}`)
  }
  if (predictedClass === 'no_reaction' || predictedClass === 'partial' || predictedClass === 'unreadable') {
    return { reagentId: definition.reagent_id, presumptiveGroup: null, candidates: [] }
  }
  const color = references.find((item) => item.reagent === reagentName && item.analyte === predictedClass)
  if (!color) throw new Error(`Missing reference colour for ${reagentName}/${predictedClass}`)
  const candidates = references
    .filter((item) => item.reagent === reagentName && item.group === color.group)
    .map((item) => item.analyte)
  return {
    reagentId: definition.reagent_id,
    presumptiveGroup: color.group,
    candidates,
  }
}
