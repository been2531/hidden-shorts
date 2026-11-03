import sys, supertonic
tts=supertonic.TTS(model="supertonic-3"); st=tts.get_voice_style("M1")
w,_=tts.synthesize(sys.argv[1],voice_style=st,total_steps=8,speed=1.1,lang=sys.argv[3],silence_duration=0.0)
tts.save_audio(w,sys.argv[2])
