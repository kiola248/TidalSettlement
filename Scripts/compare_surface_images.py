"""Small PNG reader for numerical comparison of unchanged UE screenshots."""
import struct,zlib,math,json
from pathlib import Path
from functools import lru_cache

@lru_cache(maxsize=6)
def read_png(path):
 data=Path(path).read_bytes();assert data[:8]==b'\x89PNG\r\n\x1a\n';pos=8;compressed=bytearray()
 while pos<len(data):
  size=struct.unpack('>I',data[pos:pos+4])[0];tag=data[pos+4:pos+8];chunk=data[pos+8:pos+8+size];pos+=12+size
  if tag==b'IHDR':w,h,depth,color,_,_,interlace=struct.unpack('>IIBBBBB',chunk);assert depth==8 and color in [2,6] and interlace==0
  elif tag==b'IDAT':compressed.extend(chunk)
  elif tag==b'IEND':break
 channels=4 if color==6 else 3;stride=w*channels;raw=zlib.decompress(compressed);previous=bytearray(stride);pixels=bytearray();offset=0
 for y in range(h):
  filter=raw[offset];row=bytearray(raw[offset+1:offset+1+stride]);offset+=stride+1
  for x in range(stride):
   a=row[x-channels] if x>=channels else 0;b=previous[x];c=previous[x-channels] if x>=channels else 0
   if filter==1:value=a
   elif filter==2:value=b
   elif filter==3:value=(a+b)//2
   elif filter==4:
    p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c);value=a if pa<=pb and pa<=pc else (b if pb<=pc else c)
   elif filter==0:value=0
   else:raise ValueError(filter)
   row[x]=(row[x]+value)&255
  if channels==4:
   for x in range(0,stride,4):pixels.extend(row[x:x+3])
  else:pixels.extend(row)
  previous=row
 return w,h,pixels

def compare(a,b,roi=None):
 w,h,p=read_png(a);w2,h2,q=read_png(b);assert (w,h)==(w2,h2);x0,y0,x1,y1=roi or (0,0,w,h);total=0;squared=0;changed=0;n=0
 for y in range(y0,y1):
  for x in range(x0,x1):
   i=(y*w+x)*3;ds=[abs(p[i+j]-q[i+j]) for j in range(3)];total+=sum(ds);squared+=sum(d*d for d in ds);changed+=max(ds)>6;n+=1
 mse=squared/(n*3)
 return dict(width=w,height=h,roi=[x0,y0,x1,y1],mean_abs_rgb_0_255=total/(n*3),pixels_over_6_percent=changed/n*100,psnr_db=10*math.log10(255*255/mse) if mse else None)
if __name__=='__main__':
 import sys
 folder=Path(__file__).resolve().parents[1]/'Saved/SurfaceOptimization';name=sys.argv[1] if len(sys.argv)>1 else 'lod';m=json.loads((folder/('run_'+name+'.json')).read_text());out=[]
 for tide in [-140,140]:
  for camera in ['overview','near','shore']:
   prefix='visual_'+name+'_'+str(tide)+'_'+camera+'_';a=folder/(prefix+'baseline.png');b=folder/(prefix+'baseline_repeat.png');c=folder/(prefix+m['config']['visual_variant']+'.png')
   if all(p.exists() for p in [a,b,c]):out.append(dict(tide=tide,camera=camera,temporal_repeat=compare(a,b),optimized_vs_repeat=compare(b,c),contact_roi_vs_repeat=compare(b,c,(80,280,1200,700))))
 (folder/('image_comparison_'+name+'.json')).write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
