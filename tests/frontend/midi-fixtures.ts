export const vlq = (n: number): number[] => {
  const a = [n & 127]
  while ((n = Math.floor(n / 128))) a.unshift((n & 127) | 128)
  return a
}
export const smf = (tracks: number[][], format = tracks.length === 1 ? 0 : 1, ppq = 480) => {
  const u32 = (n: number) => [n >>> 24, n >>> 16 & 255, n >>> 8 & 255, n & 255]
  return new Uint8Array([77,84,104,100,0,0,0,6,0,format,tracks.length >> 8,tracks.length & 255,ppq >> 8,ppq & 255,
    ...tracks.flatMap(t => [77,84,114,107,...u32(t.length + 4),...t,0,255,47,0])])
}
export const songBytes = () => smf([
  [0,255,81,3,7,161,32,...vlq(480),255,81,3,15,66,64,...vlq(1440),255,1,0],
  [0,144,60,100,...vlq(480),128,60,0,0,144,64,90,...vlq(480),128,64,0,0,144,67,80,...vlq(480),128,67,0],
])
