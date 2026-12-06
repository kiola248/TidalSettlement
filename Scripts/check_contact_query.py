"""Check fixed-world Gerstner inverse lookup against known forward-displaced points."""
import random,math,json,os
from check_gerstner_math import evaluate

def sample_world(x,y,t,scale=1,speed=1,sharp=.65):
    qx,qy=x,y
    for i in range(4):
        p,dx,dy,n,j=evaluate(qx,qy,t,scale,speed,sharp)
        rx,ry=p[0]-x,p[1]-y;det=max(j,.1)
        qx-=(dy[1]*rx-dy[0]*ry)/det;qy-=(-dx[1]*rx+dx[0]*ry)/det
    p,dx,dy,n,j=evaluate(qx,qy,t,scale,speed,sharp)
    return p,n,math.hypot(p[0]-x,p[1]-y)

def main():
    rng=random.Random(248);max_xy=0;max_z=0
    for i in range(6000):
        x,y,t=rng.uniform(-5000,9000),rng.uniform(-3500,3500),rng.uniform(0,180)
        scale=[0,1,2][i%3];sharp=.9 if scale==2 else .65
        original=evaluate(x,y,t,scale,1,sharp)[0]
        p,n,err=sample_world(original[0],original[1],t,scale,1,sharp)
        max_xy=max(max_xy,err);max_z=max(max_z,abs(p[2]-original[2]))
    assert max_xy<.05 and max_z<.05,(max_xy,max_z)
    report=dict(status='passed',samples=6000,newton_iterations=4,max_world_xy_error_cm=max_xy,max_height_error_cm=max_z,tested_amplitude_scales=[0,1,2])
    folder=os.path.join(os.path.dirname(os.path.dirname(__file__)),'Saved/ContactReview');os.makedirs(folder,exist_ok=True)
    with open(os.path.join(folder,'query_math_report.json'),'w') as f:json.dump(report,f,indent=2)
    print(json.dumps(report))
if __name__=='__main__':main()
