"""Builds the pen-style profile (800x800) and banner (2560x1440) from generated source art."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
B = '/workspace/autonomous-media-pipeline/brand/'
# profile
p = Image.open(B+'profile_final_nut_src.jpg').convert('RGB').resize((800,800), Image.LANCZOS)
p.save(B+'profile_final_nut.png')
s = p.resize((98,98), Image.LANCZOS); m = Image.new('L',(98,98),0); ImageDraw.Draw(m).ellipse((0,0,97,97),fill=255)
bg = Image.new('RGB',(98,98),(255,255,255)); bg.paste(s,(0,0),m); bg.resize((196,196),Image.NEAREST).save(B+'preview_profile_final_nut_98px.png')
# banner
src = Image.open(B+'ref/banner_pen_src.jpg').convert('RGB')
paper = tuple(int(v) for v in np.array(src)[20:60, 900:1000].reshape(-1,3).mean(0))
W,H = 2560,1440
ban = Image.new('RGB',(W,H),paper)
band = src.crop((0,215,1280,470))
bw = 1640; bh = int(band.height*bw/band.width)
band = band.resize((bw,bh), Image.LANCZOS)
mask = np.ones((bh,bw),np.float32); f=220
ramp = np.linspace(0,1,f)
mask[:, :f] *= ramp; mask[:, -f:] *= ramp[::-1]
mask = Image.fromarray((mask*255).astype('uint8'))
x0 = (W-bw)//2; y0 = 931-bh
ban.paste(band,(x0,y0),mask)
d = ImageDraw.Draw(ban)
ft = ImageFont.truetype('/usr/share/fonts/truetype/sand-box/google/Cormorant Garamond/CormorantGaramond-VariableFont_wght.ttf', 78)
try: ft.set_variation_by_name('SemiBold')
except Exception: pass
fs = ImageFont.truetype('/usr/share/fonts/truetype/sand-box/google/IBM Plex Serif/IBMPlexSerif-ThinItalic.ttf', 30)
t='H I D D E N   S Y S T E M S'; tw=d.textlength(t,font=ft)
d.text(((W-tw)/2,518),t,font=ft,fill=(28,28,28))
sub='how the world really works'; sw=d.textlength(sub,font=fs)
d.text(((W-sw)/2,608),sub,font=fs,fill=(20,120,125))
ban.save(B+'banner_pen_2560x1440.png')
pv = ban.copy(); dd = ImageDraw.Draw(pv)
dd.rectangle(((W-1546)//2,508,(W+1546)//2,931),outline=(220,0,0),width=4)
pv.save(B+'banner_pen_safe_area_preview.png')
print('top of band', y0, 'paper', paper)
