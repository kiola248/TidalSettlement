"""Analyze native standalone CSVs and correlate long frames with runtime events."""
import csv,json,re,statistics,math
from pathlib import Path
P=Path(__file__).resolve().parents[1];O=P/'Saved/Standalone1080';TEMP=Path('C:/Users/tiany/AppData/Local/Temp/TidalStandalone1080')
def q(a,p):return a[min(len(a)-1,int((len(a)-1)*p))]
def analyze(mode):
 log=(TEMP/(mode+'_stdout.log')).read_text(encoding='utf-8',errors='replace');samples=[];gc={'overview':[],'walk':[]};current=None;stages=[]
 for line in log.splitlines():
  if 'TIDAL_STAGE|stage=' in line:
   stage=int(line.rsplit('=',1)[1]);current='overview' if stage==1 else ('walk' if stage==4 else None);stages.append(stage)
  if 'CSVEvent "GC"' in line and current:
   match=re.search(r'\[Frame (\d+)\]',line)
   if match:gc[current].append(int(match[1]))
  if 'TIDAL_SAMPLE|' in line:
   m=re.search(r't=([\d.]+)\|stage=(\d+)\|index=(\d+)\|tide=([-\d.]+)\|wet=([\d.]+)\|pos=X=([-\d.]+) Y=([-\d.]+) Z=([-\d.]+)',line)
   if m:samples.append(dict(t=float(m[1]),stage=int(m[2]),index=int(m[3]),tide=float(m[4]),wet=float(m[5]),position=[float(m[6]),float(m[7]),float(m[8])]))
 result=dict(mode=mode,completed='TIDAL_BENCH_COMPLETE' in log,stages=stages,cases={},samples=samples,startup_shader_waits=log.count('Waited for PSO creation'),runtime_errors=[l for l in log.splitlines() if any(x in l for x in ['Accessed None','Fatal error','Blueprint Runtime Error'])])
 for kind,stage in [('overview',1),('walk',4)]:
  path=P/'Saved/Profiling/CSV'/('standalone1080_'+mode+'_'+kind+'.csv');rows=[]
  if not path.exists():continue
  for r in csv.DictReader(path.open(encoding='utf-8-sig')):
   try:
    value=float(r['FrameTime'])
    if value>0:rows.append(r)
   except (ValueError,TypeError,KeyError):pass
  metrics={};numeric=[k for k in rows[0] if k.startswith('GPU/') or k in ['FrameTime','GPUTime','GameThreadTime','RenderThreadTime','RHIThreadTime','GameThreadTime_CriticalPath','RenderThreadTime_CriticalPath']]
  for k in numeric:
   a=sorted(float(r.get(k,0) or 0) for r in rows);metrics[k]=dict(mean=statistics.mean(a),p50=statistics.median(a),p95=q(a,.95),p99=q(a,.99),p999=q(a,.999),maximum=a[-1])
  times=[float(r['FrameTime']) for r in rows];a=sorted(times);worst=max(1,math.ceil(len(a)*.01));case_samples=[s for s in samples if s['stage']==stage];outliers=[];elapsed=0;bins=[]
  for i,r in enumerate(rows):
   value=times[i];elapsed+=value
   if value>16.666667:outliers.append(dict(index=i,ms=value,gpu_ms=float(r.get('GPUTime',0) or 0),game_ms=float(r.get('GameThreadTime',0) or 0),gc_nearby=any(abs(i-j)<=3 for j in gc[kind]),capture_seconds=elapsed/1000))
   if i%60==0:bins.append(dict(seconds=elapsed/1000,frame_ms=value,gpu_ms=float(r.get('GPUTime',0) or 0),max_next_60_ms=max(times[i:i+60])))
  still=[]
  for x,y in zip(case_samples,case_samples[1:]):
   distance=math.sqrt(sum((a-b)**2 for a,b in zip(x['position'],y['position'])))
   if kind=='walk' and x['index']==y['index'] and distance<5:still.append(x['t'])
  result['cases'][kind]=dict(frames=len(rows),csv=str(path),duration_seconds=sum(times)/1000,average_fps=1000/statistics.mean(times),one_percent_low_fps=1000/statistics.mean(a[-worst:]),metrics=metrics,frames_over_16_67=sum(x>16.666667 for x in times),frames_over_20=sum(x>20 for x in times),frames_over_33_33=sum(x>33.333333 for x in times),gc_events=gc[kind],outliers=outliers,timeline=bins,tide_min=min(s['tide'] for s in case_samples),tide_max=max(s['tide'] for s in case_samples),route_index_min=min(s['index'] for s in case_samples),route_index_max=max(s['index'] for s in case_samples),stationary_intervals=still)
 return result
if __name__=='__main__':
 import sys
 mode=sys.argv[1];result=analyze(mode);(O/('analysis_'+mode+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 for kind,r in result['cases'].items():print(kind,dict(fps=r['average_fps'],low=r['one_percent_low_fps'],frame=r['metrics']['FrameTime'],gpu=r['metrics']['GPUTime'],over20=r['frames_over_20'],over33=r['frames_over_33_33'],gc=r['gc_events'],long=r['outliers'][:12]))
