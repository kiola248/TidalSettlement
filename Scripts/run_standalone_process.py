"""Run an independent -game process and record native-log/GPU evidence."""
import os,sys,time,json,subprocess,ctypes,socket
from ctypes import wintypes
from pathlib import Path
p=Path(__file__).resolve().parents[1];o=p/'Saved/Standalone1080';temp=Path('C:/Users/tiany/AppData/Local/Temp/TidalStandalone1080');temp.mkdir(parents=True,exist_ok=True);(temp/'Shots').mkdir(exist_ok=True)

def probe_window(pid):
 u=ctypes.windll.user32;u.SetProcessDPIAware();found=[];CALLBACK=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
 def visit(hwnd,param):
  owner=wintypes.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
  if owner.value==pid and u.IsWindowVisible(hwnd):
   rect=wintypes.RECT();u.GetClientRect(hwnd,ctypes.byref(rect));title=ctypes.create_unicode_buffer(512);u.GetWindowTextW(hwnd,title,512)
   if rect.right>0 and rect.bottom>0:found.append(dict(title=title.value,width=rect.right,height=rect.bottom,minimized=bool(u.IsIconic(hwnd)),foreground=u.GetForegroundWindow()==hwnd))
  return True
 u.EnumWindows(CALLBACK(visit),0);return found

mode=sys.argv[1];parent=int(sys.argv[2]) if len(sys.argv)>2 else 0;manifest=o/('process_'+mode+'.json');state={'mode':mode,'status':'waiting_for_editor_exit','parent_editor_pid':parent}
def save():manifest.write_text(json.dumps(state,indent=2),encoding='utf-8')
save()
if parent:
 handle=ctypes.windll.kernel32.OpenProcess(0x00100000,False,parent)
 if handle:
  for _ in range(120):
   if ctypes.windll.kernel32.WaitForSingleObject(handle,500)==0:break
  else:state.update(status='error',error='Editor did not exit; no standalone measurement launched');save();sys.exit(2)
  ctypes.windll.kernel32.CloseHandle(handle)
args=['C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe',str(p/'TidalSettlement.uproject'),'/Game/TidalSettlement/Tests/L_Standalone1080','-game','-windowed','-ResX=1920','-ResY=1080','-ForceRes','-ini:Engine:[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True','-WinX=80','-WinY=80','-DDC=InstalledNoZenLocalFallback','-unattended','-nosound','-csvGpuStats','-ModelContextProtocolStartServer','-ModelContextProtocolPort=8001','-ExecCmds=ModelContextProtocol.StartServer 8001,r.ProfileGPU.ShowUI 0,r.ProfileGPU.TableFormatting 1,ProfileGPU','-abslog='+str(temp/(mode+'.log')),'-stdout','-FullStdOutLogOutput']
if mode=='pilot':args.append('-BenchPilot')
if mode=='cap60':args.append('-BenchCap60')
flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
with open(temp/(mode+'_stdout.log'),'wb') as output:
 game=subprocess.Popen(args,stdout=output,stderr=subprocess.STDOUT,creationflags=flags);state.update(status='running',pid=game.pid,command=args,started_unix=time.time(),native_log=str(temp/(mode+'.log')));save();monitor=None
 try:
  monitor_file=open(temp/(mode+'_gpu.csv'),'wb');monitor=subprocess.Popen(['nvidia-smi','--query-gpu=timestamp,name,driver_version,pstate,utilization.gpu,clocks.gr,clocks.mem,temperature.gpu,power.draw,clocks_throttle_reasons.sw_thermal_slowdown,clocks_throttle_reasons.hw_thermal_slowdown,clocks_throttle_reasons.sw_power_cap','--format=csv','-l','1'],stdout=monitor_file,stderr=subprocess.STDOUT,creationflags=flags)
 except Exception as ex:state['gpu_monitor_error']=str(ex)
 runtime_probed=False;window_samples=[]
 while game.poll() is None:
  try:
   windows=probe_window(game.pid)
   if windows:
    window_samples.append(dict(unix=time.time(),windows=windows));(o/('window_'+mode+'.json')).write_text(json.dumps(window_samples,ensure_ascii=False),encoding='utf-8')
   if not runtime_probed and time.time()-state['started_unix']<25:
    try:
     connection=socket.create_connection(('127.0.0.1',8001),timeout=.1);connection.close()
     import mcp_perf_client
     mcp_perf_client.URL='http://127.0.0.1:8001/mcp';client=mcp_perf_client.Client();tools=client.tool('list_toolsets');(o/('runtime_mcp_'+mode+'.json')).write_text(json.dumps(dict(connected=True,port=8001,toolsets=tools),ensure_ascii=False,indent=2),encoding='utf-8');runtime_probed=True
    except OSError:pass
  except Exception as ex:state['monitor_warning']=str(ex)
  if (o/('abort_'+mode+'.flag')).exists() or time.time()-state['started_unix']>720:
   game.terminate();state['aborted']=True;break
  time.sleep(1)
 game.wait();state.update(status='exited',exit_code=game.returncode,finished_unix=time.time());save()
 if monitor:monitor.terminate();monitor.wait();monitor_file.close()
print(json.dumps(state))
