import sys,json
from faster_whisper import WhisperModel
m=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=2)
import subprocess,numpy as np
a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",sys.argv[1],"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True,check=True).stdout,np.int16).astype(np.float32)/32768
segs,_=m.transcribe(a,word_timestamps=True)
out=[{"w":w.word.strip(),"s":round(w.start,2),"e":round(w.end,2)} for s in segs for w in s.words]
print(json.dumps(out)); json.dump(out,open(sys.argv[2],"w"))
