#define main unitMain
#include "units/descent/descent.cpp"
#undef main
#include "writer.hpp"
static out::Scene SC;static Frame*F;
static out::P w(V p){return {p.x,-p.y,-p.z};}
static out::P c(V p){return {p.x,p.y,p.z};}
static int cls(Mat m){switch(m){
 case Floor:case Landing:return out::Floor;case Post:case Track:case Threshold:case Handle:return out::Metal;
 case SideGallery:case LowerGallery:case GalleryWall:case GalleryFace:case FarHall:return out::Outdoor;case Plinth:return out::Dark;default:return out::Stone;}}
static V look(V p,V a,Mat m,float aa){V d=p-F->cam.o;float z=d.dot(F->cam.fw);z=fabsf(z)<.05f?.05f:z;d=d/fabsf(z);Pixel q;q.iz=1/fabsf(z);q.u=a.x;q.v=a.y;q.w=a.z;q.m=m;return F->shade(p,d,q,aa,0);}
static void quad(Vertex a,Vertex b,Vertex cc,Vertex d,Mat m){
 Vertex q[]={a,b,cc,d};
 bool flat=true;for(auto&v:q)flat&=sq(v.a.x-a.a.x)+sq(v.a.y-a.a.y)+sq(v.a.z-a.a.z)<1e-12f;
 V e=b.p-a.p,f=d.p-a.p,g=a.p+e+f-cc.p;
 if(flat&&g.dot(g)<1e-8f&&e.dot(e)>.0025f&&f.dot(f)>.0025f&&m!=Post){
  // clip the axis-aligned sheet to the part any camera of this shot can see
  V lo={-6,-3.1f,-8},hi={6,4.2f,6.5f},A=a.p,C=cc.p;
  auto clip=[&](float&x,float l,float h){x=std::clamp(x,l,h);};
  for(V*v:{&A,&C}){clip(v->x,lo.x,m==PortalEnd||m==Plain?6:hi.x);clip(v->y,lo.y,hi.y);clip(v->z,lo.z,hi.z);}
  auto one=[](V q){return (fabsf(q.x)>.001f)+(fabsf(q.y)>.001f)+(fabsf(q.z)>.001f)==1;};
  V s=C-A,E{},G{};if(!one(e)||!one(f)){V at=a.a;SC.patch(w(a.p),w(e),w(f),cls(m),.007f,[=](float u,float v){return c(look(a.p+e*u+f*v,at,m,.008f));});return;}
  if(fabsf(e.x)>.001f){E={s.x,0,0};}else if(fabsf(e.y)>.001f){E={0,s.y,0};}else E={0,0,s.z};
  G=s-E;if(E.dot(E)<1e-5f||G.dot(G)<1e-5f)return;
  V at=a.a;SC.patch(w(A),w(E),w(G),cls(m),.007f,[=](float u,float v){return c(look(A+E*u+G*v,at,m,.008f));});return;
 }
 out::P p[4],k[4];for(int i=0;i<4;i++){p[i]=w(q[i].p);k[i]=c(look(q[i].p,q[i].a,m,.02f));}
 SC.quad(p,k,cls(m));
 if(m>=RailLedge&&m<=RailReturn&&(m==RailTop||m==RailLedge))SC.line(p[3],p[2]);
}
int main(int,char**a){
 std::string d=a[1];Frame f(64,36,170);F=&f;hookQuad=quad;f.arch();
 // what the sliding glass mirrors: the garden of Frame::doorway(), on a plane 3.5 m in front of the glass
 SC.patch(w({-4,-3.2f,DO-3.5f}),w({10,0,0}),w({0,4.4f,0}),out::Mirror,.008f,[](float a,float b){float u=-4+10*a,v=-3.2f+4.4f*b;
  float green=noise(u*3.4f,v*2.7f)+.64f*noise(u*7.2f,v*7.8f)+.29f*noise(u*27,v*30)+.15f*noise(u*78,v*68);
  float cloud=max(fall(u-1.19f,.17f)*fall(v+1.91f+.31f*(u-1.19f),.054f),fall(u-1.97f,.08f)*fall(v+1.66f,.04f))*(.94f+green*.87f);
  float crown=max(max(.47f*fall(u-.13f,.27f),.38f*fall(u-.77f,.23f)),max(.42f*fall(u-1.99f,.21f),.31f*fall(u+.65f,.14f)));
  crown=max(crown,.28f*fall(u-1.37f,.36f)+.23f*fall(u-1.58f,.14f));
  float twig=noise(u*16,v*13)+.7f*noise(u*39,v*31)+.54f*noise(u*81,v*58);
  float edge= -1.048f-crown-.12f*green-.13f*noise(u*22,1.5f)-.05f*noise(u*87.f,v*39.f)-.084f*twig;
  V o=mix(V{132,164,202},V{182,201,221},smooth(-2.45f,-1.15f,v))+cloud*53;
  o=mix(o,V{123,119,82}+green*24+noise(u*32,v*34)*18+twig*15,smooth(edge-.02f,edge+.024f,v));
  return c(mix(o+cloud*9,V{132,146,153},smooth(-.01f,.04f,v)));},false);
 SC.atlas(d+"/descent");SC.save(d+"/descent");
 printf("descent %zu verts %zu tris\n",SC.v.size(),SC.t.size()/3);
 FILE*o=fopen((d+"/descent.cam").c_str(),"w");auto W=[](V p){return V{p.x,-p.y,-p.z};};
 for(int i=107;i<257;i++){Cam k(i);out::camera(o,i,W(k.o),W(k.rt),W(k.dn)*-1.f,W(k.fw),focal,800,450,lensK1,lensK2);}fclose(o);
 // moving door leaves: frame, inner edge of the left leaf, inner edge of the right leaf, plane z, x limits, height
 o=fopen((d+"/descent.doors").c_str(),"w");for(int i=107;i<257;i++)fprintf(o,"%d %.5f %.5f %.5f %.5f %.5f %.5f\n",i,leaf(i,true),leaf(i,false),-DO,EX,X,H);fclose(o);
}
