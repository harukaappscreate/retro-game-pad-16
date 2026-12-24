#include <bits/stdc++.h>
using namespace std; typedef double D;
struct Geo{D c[4]; vector<array<D,2>> p;}; struct Part{int mv,B,r;D x,y,nx,ny; Geo g[4]; vector<int> net;};
int main(int ac,char**av){ ifstream f("/tmp/sa.in"); D BW,BH;int N,M,O,C; f>>BW>>BH>>N>>M>>O>>C; vector<D> w(M); for(auto&v:w)f>>v; vector<Part> P(N);
 for(auto&p:P){int k; f>>p.mv>>p.B>>p.x>>p.y>>p.r>>p.nx>>p.ny>>k; for(int r=0;r<4;r++){for(int i=0;i<4;i++)f>>p.g[r].c[i]; p.g[r].p.resize(k); p.net.resize(k); for(int i=0;i<k;i++)f>>p.g[r].p[i][0]>>p.g[r].p[i][1]>>p.net[i];}}
 vector<array<D,4>> oc(O); for(auto&o:oc)for(auto&v:o)f>>v; vector<array<D,3>> ci(C); for(auto&o:ci)for(auto&v:o)f>>v; int AN; f>>AN; struct At{int a,ap,b,bp;D w;}; vector<At> A(AN); for(auto&a:A)f>>a.a>>a.ap>>a.b>>a.bp>>a.w;
 vector<vector<pair<int,int>>> np(M); for(int i=0;i<N;i++)for(size_t k=0;k<P[i].net.size();k++)if(P[i].net[k]>=0&&w[P[i].net[k]]>0)np[P[i].net[k]].push_back({i,(int)k});
 vector<vector<int>> pa(N),pn(N); for(int i=0;i<AN;i++){pa[A[i].a].push_back(i);pa[A[i].b].push_back(i);} for(int i=0;i<N;i++){set<int>s;for(int n:P[i].net)if(n>=0&&w[n]>0)s.insert(n);pn[i].assign(s.begin(),s.end());}
 auto px=[&](int i,int k){auto&p=P[i];return array<D,2>{p.x+p.g[p.r].p[k][0],p.y+p.g[p.r].p[k][1]};};
 auto mst=[&](int n){auto&v=np[n];int m=v.size(); if(m<2||m>40)return 0.0; static D d[64];static bool u[64];static array<D,2> q[64]; for(int i=0;i<m;i++){q[i]=px(v[i].first,v[i].second);d[i]=1e9;u[i]=0;} d[0]=0;D s=0;for(int t=0;t<m;t++){int b=-1;for(int i=0;i<m;i++)if(!u[i]&&(b<0||d[i]<d[b]))b=i;u[b]=1;s+=d[b];for(int i=0;i<m;i++)if(!u[i]){D e=fabs(q[i][0]-q[b][0])+fabs(q[i][1]-q[b][1]);if(v[i].first==v[b].first)e*=.3;d[i]=min(d[i],e);}}return s*w[n];};
 auto box=[&](int i){auto&p=P[i];auto&c=p.g[p.r].c;return array<D,4>{p.x+c[0],p.y+c[1],p.x+c[2],p.y+c[3]};};
 const D G=.1; auto legal=[&](int i){auto b=box(i); if(b[0]<1.2||b[1]<1.2||b[2]>BW-1.2||b[3]>BH-1.2)return false; for(auto&o:oc)if(b[0]<o[2]&&o[0]<b[2]&&b[1]<o[3]&&o[1]<b[3])return false; for(auto&c:ci){D x=min(max(c[0],b[0]),b[2]),y=min(max(c[1],b[1]),b[3]);if(hypot(x-c[0],y-c[1])<c[2])return false;} for(int j=0;j<N;j++)if(j!=i&&P[j].B){auto o=box(j);if(b[0]<o[2]+G&&o[0]<b[2]+G&&b[1]<o[3]+G&&o[1]<b[3]+G)return false;}return true;};
 auto pc=[&](int i){D s=0;for(int n:pn[i])s+=mst(n);for(int a:pa[i]){auto&t=A[a];auto u=px(t.a,t.ap),v=px(t.b,t.bp);s+=t.w*(fabs(u[0]-v[0])+fabs(u[1]-v[1]));} s+=.12*hypot(P[i].x-P[i].nx,P[i].y-P[i].ny); return s;};
 vector<int> mv; for(int i=0;i<N;i++)if(P[i].mv)mv.push_back(i); mt19937_64 R(atoi(av[1])); auto U=[&]{return uniform_real_distribution<D>(0,1)(R);};
 int il=0; for(int i:mv)if(!legal(i)){il++; for(D r=.5;r<90;r+=.5){bool ok=0;for(int t=0;t<60;t++){D a=U()*6.2832;P[i].x=round((P[i].nx+r*cos(a))*10)/10;P[i].y=round((P[i].ny+r*sin(a))*10)/10;if(legal(i)){ok=1;break;}}if(ok)break;}}
 long IT=atol(av[2]); D T0=30,T1=.05; for(long k=0;k<IT;k++){D fr=(D)k/IT,T=T0*pow(T1/T0,fr);D win=40*pow(.4/40,fr); int i=mv[R()%mv.size()]; auto&p=P[i]; D ox=p.x,oy=p.y;int orr=p.r; D u=U();
   if(u<.15){int j=mv[R()%mv.size()]; if(j==i)continue; auto&q=P[j]; D c0=pc(i)+pc(j); swap(p.x,q.x);swap(p.y,q.y); if(legal(i)&&legal(j)){D c1=pc(i)+pc(j);if(c1<=c0||U()<exp((c0-c1)/T))continue;} swap(p.x,q.x);swap(p.y,q.y); continue;}
   D c0=pc(i); if(u<.35)p.r=R()%4; else{p.x=round((p.x+(U()*2-1)*win)*10)/10;p.y=round((p.y+(U()*2-1)*win)*10)/10; if(u<.5)p.r=R()%4;}
   if(!legal(i)){p.x=ox;p.y=oy;p.r=orr;continue;} D c1=pc(i); if(c1>c0&&U()>=exp((c0-c1)/T)){p.x=ox;p.y=oy;p.r=orr;}}
 D tot=0;for(int n=0;n<M;n++)tot+=mst(n);D at=0;for(auto&t:A){auto u=px(t.a,t.ap),v=px(t.b,t.bp);at+=t.w*(fabs(u[0]-v[0])+fabs(u[1]-v[1]));} int bad=0;for(int i:mv)bad+=!legal(i); fprintf(stderr,"init_illegal %d  wire %.0f attach %.0f illegal %d\n",il,tot,at,bad);
 printf("%.1f %d\n",tot+at,bad); for(int i=0;i<N;i++)printf("%g %g %d\n",P[i].x,P[i].y,P[i].r*90);
}
