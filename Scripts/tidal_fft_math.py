"""Deterministic Phillips spectra and independent CPU inverse FFT reference (cm, seconds)."""
import math,cmath,random,struct,json
N=64
CASCADES=[dict(name='Long',length=9600,rms=16,min_wave=3200,max_wave=9000,rotation=0,seed=603),dict(name='Short',length=2700,rms=5,min_wave=320,max_wave=1400,rotation=37,seed=1603)]
def spectrum(cfg):
 rng=random.Random(cfg['seed']);values=[];wind=math.radians(20-cfg['rotation']);L=900*900/980
 for y in range(N):
  for x in range(N):
   kx=2*math.pi*(x if x<N//2 else x-N)/cfg['length'];ky=2*math.pi*(y if y<N//2 else y-N)/cfg['length'];k=math.hypot(kx,ky)
   if k==0:values.append(0j);continue
   wavelength=2*math.pi/k
   band=1 if cfg['min_wave']<=wavelength<=cfg['max_wave'] else 0
   direction=(kx*math.cos(wind)+ky*math.sin(wind))/k
   energy=math.exp(-1/(k*L)**2)*direction**4/k**4*math.exp(-(k*25)**2)*band
   values.append(complex(rng.gauss(0,1),rng.gauss(0,1))*math.sqrt(energy/2))
 gain=cfg['rms']*N*N/math.sqrt(max(2*sum(abs(v)**2 for v in values),1e-30));values=[v*gain for v in values]
 scale=max(max(abs(v.real),abs(v.imag)) for v in values)*1.001
 quantized=[];pixels=bytearray()
 for v in values:
  real=round((v.real/scale*.5+.5)*65535);imag=round((v.imag/scale*.5+.5)*65535)
  pixels.extend([imag//256,real%256,real//256,imag%256]);quantized.append(complex((real/65535*2-1)*scale,(imag/65535*2-1)*scale))
 return quantized,scale,pixels

def evolve(seed,length,t,speed=1):
 result=[]
 for y in range(N):
  for x in range(N):
   k=2*math.pi/length*math.hypot(x if x<N//2 else x-N,y if y<N//2 else y-N);phase=math.sqrt(980*k)*t*speed;e=cmath.exp(1j*phase)
   result.append(seed[y*N+x]*e+seed[((-y)%N)*N+(-x)%N].conjugate()*e.conjugate())
 return result

def ifft1(values):
 n=len(values)
 if n==1:return values
 even=ifft1(values[::2]);odd=ifft1(values[1::2]);out=[0j]*n
 for j in range(n//2):
  v=cmath.exp(2j*math.pi*j/n)*odd[j];out[j]=(even[j]+v)/2;out[j+n//2]=(even[j]-v)/2
 return out

def ifft2(values):
 rows=[ifft1(values[y*N:(y+1)*N]) for y in range(N)]
 for x in range(N):
  col=ifft1([rows[y][x] for y in range(N)])
  for y in range(N):rows[y][x]=col[y]
 return [v for row in rows for v in row]

def write_assets(folder):
 folder.mkdir(parents=True,exist_ok=True);manifest=[]
 for cfg in CASCADES:
  values,scale,pixels=spectrum(cfg);header=struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,N,N,32,0x28)
  (folder/('FFTSeed_'+cfg['name']+'.tga')).write_bytes(header+pixels);manifest.append(dict(cfg,decode_scale=scale))
 (folder/'fft_spectra.json').write_text(json.dumps(manifest,indent=2))
 return manifest
