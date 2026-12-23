import torch,torch.nn as nn,torch.nn.functional as F
def prep(img):                                  # n,3,116,92（0–1） -> n,3,58,46，减掉这张脸自己的平均色，除以明暗起伏
    x=F.avg_pool2d(img,2);m=x.mean((2,3),keepdim=True);s=x.mean(1,keepdim=True).flatten(1).std(1).view(-1,1,1,1).clamp(min=.05);return (x-m)/s
def sep(a,b,s):return nn.Sequential(nn.Conv2d(a,a,3,s,1,groups=a,bias=False),nn.BatchNorm2d(a),nn.ReLU(),nn.Conv2d(a,b,1,bias=False),nn.BatchNorm2d(b),nn.ReLU())
class Net(nn.Module):
    def __init__(s):
        super().__init__();s.c1=nn.Sequential(nn.Conv2d(3,16,5,2,2,bias=False),nn.BatchNorm2d(16),nn.ReLU());s.b=nn.ModuleList([sep(16,32,1),sep(32,48,2),sep(48,48,1),sep(48,64,2),sep(64,64,1)]);s.h=nn.Sequential(nn.Conv2d(64,16,1,bias=False),nn.BatchNorm2d(16),nn.ReLU());s.f1=nn.Linear(16*8*6,32);s.f2=nn.Linear(32,3);s.drop=nn.Dropout(.25);s.seg=nn.Conv2d(48,1,1)
    def forward(s,x,full=False):
        x=s.c1(x);g=None
        for i,b in enumerate(s.b):
            x=b(x)
            if i==2:g=x
        e=F.relu(s.f1(s.drop(s.h(x).flatten(1))));o=s.f2(e);return (o,s.seg(g),e) if full else o
