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
}

const definitions = kits as Record<string, KitDefinition>
const references = referenceColors as ReferenceColor[]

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
