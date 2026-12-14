#include "units/crossing/chamber.hpp"
#include "writer.hpp"
static out::Scene*S;static const View*view;
static out::P w(V p){return {p.x,-p.y,-p.z};}
static out::P c(V p){return {p.x,p.y,p.z};}
static Film film(1600,900);
static V back(V p){return view->lens.eye+view->lens.direction(p.x+.5f,p.y+.5f)*p.z;}
static void quad(Vertex a,Vertex b,Vertex cc,Vertex d){
 Vertex q[]={a,b,cc,d};out::P p[4],k[4];
 for(int i=0;i<4;i++){if(q[i].p.z<.05f)return;V g=back(q[i].p);p[i]=w(g);k[i]=c(q[i].col);}
 S->quad(p,k,out::Stone);
}
static Ray to(V p){V d=p-view->lens.eye;float z=dot(d,view->lens.ez);return {view->lens.eye,d/(abs(z)<.05f?.05f:z)};}
int main(int,char**a){
 std::string d=a[1];
 {out::Scene s;S=&s;View v(296,1600);view=&v;
  auto sheet=[&](V o,V e,V g,int m,float tex,auto fn){s.patch(w(o),w(e),w(g),m,tex,[=](float u,float q){return c(fn(o+e*u+g*q));});};
  auto wall=[&](V p){V t=v.lens.screen(p);return returnWall(v,to(p),p,std::clamp(t.x,380.f,1300.f),std::clamp(t.y,0.f,588.f));};
  sheet({0,-3.6f,0},{3.91f,0,0},{0,6.2f,0},out::Stone,.006f,wall);
  sheet({3.91f,-3.6f,0},{0,0,-5.5f},{0,6.2f,0},out::Stone,.006f,[&](V p){Ray r=to(p);return returnWall(v,r,{4,p.y,p.z},1000,300);});
  // wall line x=0: above and below the window; colours from the unit's own window()
  auto side=[&](V p){Ray r=to(p);return window(r,p,v);};
  sheet({0,-3.9f,0},{0,0,-6},{0,1.55f,0},out::Stone,.006f,side);
  sheet({0,0,0},{0,0,-6},{0,.827f,0},out::Stone,.006f,side);
  sheet({0,.827f,0},{0,0,-6},{0,2.4f,0},out::Outdoor,.006f,side);
  // reveal between the wall line and the glass
  sheet({glass,0,0},{-glass,0,0},{0,0,-6},out::Floor,.006f,[&](V p){return side({0,-.001f,p.z+(-p.x)*0});});
  sheet({glass,-2.35f,0},{-glass,0,0},{0,0,-6},out::Stone,.006f,[&](V p){return V(150,153,151)+V(16.f*smooth(-3.5f,0,p.z));});
  sheet({reveal,-2.35f,0},{-reveal,0,0},{0,2.35f,0},out::Stone,.006f,[&](V p){return V(170,168,170)-V(9*(fall((p.y+2.35f)/.2f)+fall(p.y/.2f)));});
  // the outside: gallery floor, then the far elevation at x=-10
  sheet({-3.3f,0,14},{3.3f+glass,0,0},{0,0,-20},out::Outdoor,.006f,[&](V p){Ray r=to(p);V past=courtyard({{0,0,0},{-10,-1,3}});return p.x<-2.044f?mix(past,gallery(r,past,p.x,p.z),.6f):gallery(r,past,p.x,p.z);});
  sheet({-10,-9,-3},{0,0,46},{0,13,0},out::Outdoor,.0225f,[&](V p){Ray r=to(p);return courtyard(r);});
  sheet({-10,-40,-3},{0,0,46},{0,31,0},out::Outdoor,.0225f,[&](V p){Ray r=to({p.x,-9,p.z});return courtyard(r);});
  s.atlas(d+"/crossing");
  auto pane=[&](float x,float y0,float y1,float z0,float z1){V q[]={{x,y0,z0},{x,y0,z1},{x,y1,z1},{x,y1,z0}};out::P p[4],k[4];for(int i=0;i<4;i++){p[i]=w(q[i]);k[i]={190,215,212};}s.quad(p,k,out::Glass);};
  pane(glass,-2.35f,0,-6,0);pane(-2.044f,-.827f,0,-6,14);
  auto bar=[&](V o,V e,V g){V q[]={o,o+e,o+e+g,o+g};out::P p[4],k[4];for(int i=0;i<4;i++){p[i]=w(q[i]);k[i]={28,33,35};}s.quad(p,k,out::Dark);};
  for(float z:{nearJoint,farJoint})bar({glass+.004f,-2.35f,z-.005f},{0,0,.01f},{0,2.35f,0});
  for(float y:{-2.345f,-.012f})bar({glass+.004f,y,-6},{0,0,6},{0,.012f,0});
  bar({glass+.004f,-2.35f,-.02f},{0,0,.02f},{0,2.35f,0});
  s.save(d+"/crossing");printf("crossing %zu verts\n",s.v.size());
 }
 FILE*o=fopen((d+"/crossing.cam").c_str(),"w");
 for(int f=257;f<335;f++){
  out::Scene s;S=&s;View v(f,1600);view=&v;hookQuad=quad;stairs(film,v);
  // the overhead flight: the unit defines its outline in the picture at depth 3.05
  auto&q=v.slab;const int N=40,M=30;std::vector<V> P((N+1)*(M+1)),C=P;
  for(int part=0;part<2;part++){
   for(int j=0;j<=M;j++)for(int i=0;i<=N;i++){
    float t=float(i)/N,u=float(j)/M,x,y;
    if(!part){float top=-60-q.y;float dy=top*u;float l=q.x+dy*q.leftSlope,r=1700;x=mix(l,r,t);y=q.y+dy+q.tilt*(x-q.x)/(q.right-q.x)*(1-u);}
    else{y=q.y+q.tilt+u*(960-q.y-q.tilt);float l=q.right+(y-q.y-q.tilt)*q.rightSlope;x=mix(l,max(l,1700.f),t);}
    P[j*(N+1)+i]=v.lens.eye+v.lens.direction(x,y)*3.05f;C[j*(N+1)+i]=plaster(v,x,y,q,!part);
   }
   for(int j=0;j<M;j++)for(int i=0;i<N;i++){int k=j*(N+1)+i,g[]={k,k+1,k+N+2,k+N+1};out::P p[4],c4[4];for(int n=0;n<4;n++){p[n]=w(P[g[n]]);c4[n]=c(C[g[n]]);}s.quad(p,c4,out::Stone);}
   if(!part){s.line(w(P[0]),w(P[N]));s.line(w(P[0]),w(P[M*(N+1)]));}else s.line(w(P[0]),w(P[M*(N+1)]));
  }
  char n[20];snprintf(n,20,"/%03d",f);s.save(d+n);
  auto W=[](V p){return V{p.x,-p.y,-p.z};};out::camera(o,f,W(v.lens.eye),W(v.lens.ex),W(v.lens.ey)*-1.f,W(v.lens.ez),focal,800,450,radial*focal*focal*1e-6,0);
 }
 fclose(o);
}
