"""Generate a continuous graded ocean grid; fine near the settlement, coarse offshore."""
import os,json,math
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def axis(inner,outer,step=40):
    inside=[-inner+i*step for i in range(round(2*inner/step)+1)]
    edge=inner;spacing=step;outside=[]
    while edge<outer:
        spacing=min(500,spacing*1.18);edge=min(outer,edge+spacing);outside.append(edge)
    return [-v for v in reversed(outside)]+inside+outside

def write():
    xs=axis(6000,15000);ys=axis(2500,13000)
    folder=os.path.join(ROOT,'SourceAssets');os.makedirs(folder,exist_ok=True)
    path=os.path.join(folder,'TidalSea_Gerstner.obj');cols=len(xs);rows=len(ys)
    def span(values,i):return max(values[min(i+1,len(values)-1)]-values[i],values[i]-values[max(0,i-1)])
    with open(path,'w',encoding='ascii') as f:
        f.write('# UE FBX OBJ importer preserves axes: Z-up grid with planar UVs.\no TidalSea_Gerstner\n')
        for y in ys:
            for x in xs:f.write('v %.6f %.6f 0\n'%(x,y))
        for j in range(rows):
            for i in range(cols):f.write('vt %.6f %.6f\n'%((xs[i]+15000)/30000,(ys[j]+13000)/26000))
        f.write('vn 0 0 1\ns 1\n')
        for j in range(rows-1):
            for i in range(cols-1):
                a=j*cols+i+1;b=a+1;c=a+cols;d=c+1
                f.write('f %d/%d/1 %d/%d/1 %d/%d/1\n'%(a,a,b,b,d,d))
                f.write('f %d/%d/1 %d/%d/1 %d/%d/1\n'%(a,a,d,d,c,c))
    report=dict(vertices=cols*rows,triangles=2*(cols-1)*(rows-1),columns=cols,rows=rows,near_cell_cm=40,far_cell_max_cm=500,size_cm=[30000,26000],fine_region_cm=[12000,5000])
    with open(os.path.join(folder,'wave_grid.json'),'w') as f:json.dump(report,f,indent=2)
    print(json.dumps(report))
if __name__=='__main__':write()

