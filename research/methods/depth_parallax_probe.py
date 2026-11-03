"""Probe: Depth-Anything-V2-Small (Apache-2.0, ONNX, CPU) depth -> 2.5D parallax dolly clip.
Usage: nice -n 19 python3 depth_parallax_probe.py in.jpg out_dir [seconds] [fps]"""
import sys, time, os, numpy as np, cv2, onnxruntime as ort, subprocess
src, out = sys.argv[1], sys.argv[2]; secs=float(sys.argv[3]) if len(sys.argv)>3 else 3; fps=int(sys.argv[4]) if len(sys.argv)>4 else 30
os.makedirs(out, exist_ok=True)
so = ort.SessionOptions(); so.intra_op_num_threads = 2; so.inter_op_num_threads = 1
t0=time.time(); sess = ort.InferenceSession('/workspace/models/depth/da2s.onnx', so, providers=['CPUExecutionProvider']); t_load=time.time()-t0
img = cv2.imread(src); H,W = img.shape[:2]
# 518 on short side, multiple of 14
s = 518/min(H,W); h=int(round(H*s/14))*14; w=int(round(W*s/14))*14
x = cv2.resize(img,(w,h))[:,:,::-1].astype(np.float32)/255.
x = (x-np.array([0.485,0.456,0.406]))/np.array([0.229,0.224,0.225])
x = x.transpose(2,0,1)[None].astype(np.float32)
t0=time.time(); d = sess.run(None,{sess.get_inputs()[0].name:x})[0].squeeze(); t_depth=time.time()-t0
d = cv2.resize(d,(W,H)); d=(d-d.min())/(d.max()-d.min()+1e-6)  # 1 = near
d = cv2.GaussianBlur(d,(0,0),3)
cv2.imwrite(f'{out}/depth.png',(d*255).astype(np.uint8))
n=int(secs*fps); yy,xx=np.mgrid[0:H,0:W].astype(np.float32); cx,cy=W/2,H/2
t0=time.time()
ff = subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(fps),'-i','-',
  '-vf','scale=1080:1920:flags=lanczos','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-threads','2',f'{out}/parallax.mp4'],stdin=subprocess.PIPE)
for i in range(n):
    t=i/(n-1); e=t*t*(3-2*t)
    zoom=1.0+0.10*e            # dolly-in: near layers grow more
    pan=-18*e                  # slight lateral move, near pixels shift more
    k = 1 + (zoom-1)*(0.3+1.4*d)
    mx = cx+(xx-cx)/k - pan*d; my = cy+(yy-cy)/k
    fr = cv2.remap(img,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    ff.stdin.write(fr.tobytes())
ff.stdin.close(); ff.wait(); t_anim=time.time()-t0
print(f'load {t_load:.2f}s depth {t_depth:.2f}s ({w}x{h}) anim {n} frames {t_anim:.1f}s = {t_anim/n*1000:.0f} ms/frame incl encode to 1080x1920')
