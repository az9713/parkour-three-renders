#include <charconv>
#include <climits>
#include "units/return/raster.hpp"
#include "units/return/stair.hpp"
#include "units/return/optics.hpp"
#include "writer.hpp"
static out::Scene*S;static int mat;static V eye;static bool early;
static out::P w(V p){return {p.x,p.y,-p.z};}
static out::P c(V p){return {p.x,p.y,p.z};}
// the C++ draws a few near edges over everything: slide those towards the lens, which keeps their place in the picture
static void tri(Vertex a,Vertex b,Vertex d){if(hookFront&&early)for(auto*q:{&a,&b,&d})q->p=eye+(q->p-eye)*.8f;out::P p[]={w(a.p),w(b.p),w(d.p)},k[]={c(a.c),c(b.c),c(d.c)};S->tri(p,k,mat);}
int main(int,char**a){
 std::string d=a[1];hookTri=tri;
 {out::Scene s;Atrium at(160,90,464);Camera ref(464,1600);
  // glazed roof beyond the gallery, the upper light well and the far window, from the unit's own colours
  s.patch(w({-9,7.04f,-4}),w({18,0,0}),w({0,0,22}),out::Outdoor,.012f,[&](float u,float v){V p={-9+18*u,7.04f,-4+22*v};V q=ref.pixel(p);return q.z>50||dot(p-ref.o,ref.f)<.1f?out::P{205,214,216}:c(at.roof(med(q.x,-700,2300),med(q.y,-700,1100)));},false);
  s.patch(w({-60,-.05f,-12}),w({80,0,0}),w({0,0,29.2f}),out::Outdoor,.05f,[&](float,float v){return c(mix(C{150,160,160},C{186,194,192},v));},false);
  s.patch(w({-40,-.1f,17}),w({49,0,0}),w({0,7.2f,0}),out::Outdoor,.02f,[&](float u,float v){C g=trees()(.2f+u*1.6f,.82f-.80f*v);return c(g.z>g.x+49?C{150,184,206}:mix(g*.62f,C{120,140,146},.18f));},false);
  // the far side of the light court: a plain stand-in for the per-pixel glass() and voids() layers
  s.patch(w({-9,0,-9}),w({0,0,26}),w({0,7.04f,0}),out::Outdoor,.012f,[&](float u,float v){float z=26*u,y=7.04f*v,j=fabsf(z-1.6f*roundf(z/1.6f));C g=mix(C{104,146,152},C{164,194,196},v);if(y<3.f)g=mix(g,trees()(.3f+u,.8f-.25f*y)*.7f,.55f);if(j<.02f)g=g*.72f;if((y>3.f&&y<3.55f)||y>6.5f)g=C{184,196,196};return c(g);},false);
  auto&green=trees();
  s.patch(w({9.48f,0,G[29]}),w({0,0,-6.5f}),w({0,3.56f,0}),out::Outdoor,.01f,[&](float a,float b){float wd=a*6.5f,Y=b*3.56f,u=wd*.42f,top=1.16f+.59f*u,bottom=.45f+.11f*u;
   C far=C{183,192,188}-7*bell(Y,1.22f,.66f)+4*u;float fd=top-Y;
   if(fd>0&&Y>bottom){float k=fd/(top-bottom);C leaf=green(.236f+.214f*u,.082f+k*.73f+.034f*noise(76*u,15*k));far=leaf.z>leaf.x+49?C{173,187,199}:mix(C{169,180,166},leaf,.245f);}
   return c(far-42*bell(fd,.005f,.018f));},false);
  // what the sliding glass mirrors: the unit's own garden, 9 m in front of the glass
  s.patch(w({-16,-.6f,-10.75f}),w({30,0,0}),w({0,7.6f,0}),out::Mirror,.015f,[&](float u,float v){float y=-.6f+7.6f*v;return c(y<.4f?C{176,184,182}:mix(green(.1f+u*2.4f,.80f-.80f*std::min(1.f,(y-.4f)/3.1f)),C{196,212,212},.30f));},false);
  s.atlas(d+"/return");s.save(d+"/return");
  FILE*f=fopen((d+"/trees.ppm").c_str(),"wb");fprintf(f,"P6 %d %d 255\n",Garden::W,Garden::H);fwrite(green.img.data(),3,green.img.size(),f);fclose(f);
 }
 FILE*o=fopen((d+"/return.cam").c_str(),"w");
 for(int f=335;f<465;f++){
  out::Scene s;S=&s;Atrium z(160,90,f);eye=Camera(f,1600).o;early=f<375;
  mat=out::Stone;z.shell();mat=out::Floor;z.floor();mat=out::Stone;z.treads();z.outsideWindow();z.rail(1);z.rail(-1);z.rail(0);z.overhead();z.corridor();
  float D=G[29],LD=D+G[47],R=z.jamb(),L=G[31];int gi=std::clamp(f-378,0,67);float xL=PANES[gi][0],xR=PANES[gi][1];
  auto pane=[&](float x0,float x1,float zz,int m,C k,float y0=.004f,float y1=3.038f){if(x1<=x0)return;V q[]={{x0,y0,zz},{x1,y0,zz},{x1,y1,zz},{x0,y1,zz}};out::P p[4],e[4];for(int i=0;i<4;i++){p[i]=w(q[i]);e[i]=c(k);}s.quad(p,e,m);};
  if(f>=375){pane(L-.08f,xL,LD,out::Glass,{205,222,220});pane(xR,R-.015f,D,out::Glass,{196,220,214});
   pane(xL-.006f,xL+.004f,LD-.002f,out::Dark,{50,105,115});pane(xR-.012f,xR+.012f,D-.002f,out::Dark,{20,62,74});}
  char n[20];snprintf(n,20,"/%03d",f);s.save(d+n);if(f%40==15)printf("return %d %zu tris\n",f,s.t.size()/3);
  Camera k(f,1600);auto W=[](V p){return V{p.x,p.y,-p.z};};out::camera(o,f,W(k.o),W(k.r),W(k.up),W(k.f),G[0],G[2],G[3],G[1],0);
 }
 fclose(o);
}
