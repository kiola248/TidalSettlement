"""Small local MCP JSON-RPC client for the running Unreal MCP server."""
import json,urllib.request,time,sys
URL='http://127.0.0.1:8000/mcp'
class Client:
 def __init__(self):
  self.headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream'};self.seq=0
  self.send('initialize',{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'TidalPerformanceBaseline','version':'1'}})
  self.send('notifications/initialized',{},notify=True)
 def send(self,method,params,notify=False):
  self.seq+=1;body={'jsonrpc':'2.0','method':method,'params':params}
  if not notify:body['id']=self.seq
  req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers=self.headers,method='POST')
  with urllib.request.urlopen(req,timeout=180) as response:
   sid=response.headers.get('Mcp-Session-Id')
   if sid:self.headers['Mcp-Session-Id']=sid
   raw=response.read().decode('utf-8')
  if not raw:return None
  if raw.lstrip().startswith('{'):value=json.loads(raw)
  else:
   values=[json.loads(line[5:].strip()) for line in raw.splitlines() if line.startswith('data:')];value=next((v for v in reversed(values) if 'result' in v or 'error' in v),{})
  if 'error' in value:raise RuntimeError(value['error'])
  return value.get('result',value)
 def tool(self,name,args=None):return self.send('tools/call',{'name':name,'arguments':args or {}})
 def call(self,toolset,name,args=None):return self.tool('call_tool',{'toolset_name':toolset,'tool_name':name,'arguments':args or {}})
if __name__=='__main__':
 c=Client()
 if sys.argv[1]=='describe':r=c.tool('describe_toolset',{'toolset_name':sys.argv[2]})
 elif sys.argv[1]=='call':r=c.call(sys.argv[2],sys.argv[3],json.loads(sys.argv[4]) if len(sys.argv)>4 else {})
 else:r=c.tool(sys.argv[1],json.loads(sys.argv[2]) if len(sys.argv)>2 else {})
 print(json.dumps(r,ensure_ascii=False))
