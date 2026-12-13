const names=['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B']
export function recognizeChord(notes: number[]): string | null {
  if (!notes.length) return null
  const classes=new Set(notes.map(n=>n%12))
  if(classes.size!==3)return null
  const matches: string[]=[]
  const bass=Math.min(...notes)%12
  for(const root of classes)for(const third of [3,4]) {
    if(classes.has((root+third)%12)&&classes.has((root+7)%12))
      matches.push(names[root]+(third===3?'m':'')+(bass!==root?'/'+names[bass]:''))
  }
  return matches.length===1?matches[0]:null
}
