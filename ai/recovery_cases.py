"""Isolated octave/short-note regressions, unchanged matching, and SMF round trips."""
import base64
import json
import subprocess
import unittest
from quality_recovery import TESTS,ORIGINAL,Clip,ROOT,read,write,pairs
from evaluate import evaluate
from worker import MODEL_PATH,load_model,extract,midi_bytes

class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        truth=read(TESTS/"phase09b-challenges.json")
        cls.clip=Clip(load_model(MODEL_PATH),"technical",truth,TESTS/"phase09b-challenges.wav")
        cls.config=read(TESTS/"phase09b-locked.json")["config"]
        cls.report={k:cls.clip.score(config,True) for k,config in [("original",ORIGINAL),("candidate",cls.config)]}
        write("cases",cls.report)
    def all_found(self,tag):
        r=self.report["candidate"]
        for i,n in enumerate(r["truth"]):
            if n[4]==tag:self.assertGreaterEqual(r["mapping"][i],0,(tag,n))
    def test_single_c3(self):
        self.all_found("singleC3")
        self.assertFalse(any(n[2]==60 and n[0]<2.6 for n in self.report["candidate"]["notes"]))
    def test_true_octave(self):self.all_found("octave")
    def test_staggered_octave(self):self.all_found("staggered")
    def test_twelfth(self):self.all_found("twelfth")
    def test_double_octave(self):self.all_found("doubleOctave")
    def test_soft_upper(self):self.all_found("softUpper")
    def test_independent_attack(self):self.all_found("independentAttack")
    def test_repeated_staccato(self):self.all_found("repeated")
    def test_release_and_reproducibility(self):
        c=self.clip
        a=extract(c.out,self.config,c.mono)
        b=extract(c.out,self.config,c.mono)
        self.assertEqual(a,b)
        self.assertTrue(all(0<=x[0]<x[1]<=len(c.mono)/22050+.025 for x in a))
        self.assertEqual(midi_bytes(a,len(c.mono)/22050),midi_bytes(b,len(c.mono)/22050))
        self.assertLess(self.report["candidate"]["offsetMaeMs"],self.report["original"]["offsetMaeMs"])
    def test_one_to_one_and_tolerances(self):
        truth=[[1.,1.5,60,1],[1.07,1.4,60,1],[2,3,64,1]]
        notes=[[1.03,1.9,60,1],[2.04,3.12,64,1],[2,3,65,1]]
        mapped=pairs(truth,notes)
        self.assertEqual(sorted(x for x in mapped if x>=0),[0,1])
        score=evaluate(truth,notes)
        self.assertEqual(score["onset"]["tp"],2)
        self.assertEqual(score["offset"]["tp"],1)
        self.assertEqual(score["onset"]["fn"],1)
    def test_production_parser_round_trip(self):
        scores=read(TESTS/"phase09b-scores.json")
        payload=[]
        for section in scores.values():
            for label in ("original","pianoClean"):
                for r in section[label]["clips"].values():
                    notes=r["notes"]
                    data=midi_bytes(notes,max(n[1] for n in notes)+.02)
                    payload.append({"data":base64.b64encode(data).decode(),"notes":notes})
        js="""import {buildSync} from 'esbuild'; import {readFileSync} from 'node:fs';
        const js=buildSync({stdin:{contents:"export {parseMidi} from './frontend/src/midi/parser'",resolveDir:process.cwd()},bundle:true,format:'esm',write:false});
        const {parseMidi}=await import('data:text/javascript;base64,'+Buffer.from(js.outputFiles[0].text).toString('base64'));
        const clean=x=>x.map(n=>[Math.round(n[0]*960),Math.round(n[1]*960),n[2]]).sort();
        for(const item of JSON.parse(readFileSync(0,'utf8'))){const song=parseMidi(Uint8Array.from(Buffer.from(item.data,'base64')));
          const actual=clean(song.notes.map(n=>[n.start,n.keyEnd,n.pitch]));
          if(song.warnings.length||JSON.stringify(actual)!==JSON.stringify(clean(item.notes)))throw Error('roundtrip '+song.warnings);}
        """
        subprocess.run(["node","--input-type=module","-e",js],input=json.dumps(payload).encode(),check=True,cwd=ROOT)

if __name__=="__main__":
    unittest.main(verbosity=2)
