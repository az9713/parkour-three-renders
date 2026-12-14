// Set file: u32 verts, tris, lines | verts {f32 p[3], uv[2]; u8 rgb, mat} (24 bytes) | u32 tri[3] | f32 line[6]
// uv.x < 0 means "use the vertex colour"; otherwise sample <shot>.ppm (the atlas).
// World: right handed, +y up, camera looks along -z at yaw 0. Units are metres (Gostev's survey).
#pragma once
#include <algorithm>
#include <cstdio>
#include <cmath>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>
namespace out {
enum {Stone=0,Floor=1,Metal=2,Glass=3,Outdoor=4,Dark=5,Mirror=6};
struct P{float x,y,z;};
struct Vtx{float x,y,z,u,v;uint8_t c[4];};
struct Patch{P o,dx,dy;int mat;std::function<P(float,float)> col;int w,h,x=0,y=0;};
inline uint8_t b(float v){return uint8_t(std::clamp(v+.5f,0.f,255.f));}
struct Scene{
 std::vector<Vtx> v;std::vector<uint32_t> t;std::vector<float> l;std::vector<Patch> patches;
 void quad(const P*p,const P*c,int m){uint32_t k=v.size();for(int i=0;i<4;i++)v.push_back({p[i].x,p[i].y,p[i].z,-1,-1,{b(c[i].x),b(c[i].y),b(c[i].z),uint8_t(m)}});
  for(uint32_t i:{0,1,2,0,2,3})t.push_back(k+i);}
 void tri(const P*p,const P*c,int m){uint32_t k=v.size();for(int i=0;i<3;i++){v.push_back({p[i].x,p[i].y,p[i].z,-1,-1,{b(c[i].x),b(c[i].y),b(c[i].z),uint8_t(m)}});t.push_back(k+i);}}
 void line(P a,P c){for(float f:{a.x,a.y,a.z,c.x,c.y,c.z})l.push_back(f);}
 // colour(u,v) is evaluated once per texel, u and v in 0..1
 void patch(P o,P dx,P dy,int m,float texel,std::function<P(float,float)> f,bool edges=true){
  auto len=[](P q){return std::sqrt(q.x*q.x+q.y*q.y+q.z*q.z);};
  int w=std::clamp(int(len(dx)/texel+1),2,2040),h=std::clamp(int(len(dy)/texel+1),2,2040);
  patches.push_back({o,dx,dy,m,f,w,h});
  if(edges){P a{o.x+dx.x,o.y+dx.y,o.z+dx.z},d{o.x+dy.x,o.y+dy.y,o.z+dy.z},c{a.x+dy.x,a.y+dy.y,a.z+dy.z};line(o,a);line(a,c);line(c,d);line(d,o);}
 }
 void atlas(std::string name,int W=4096){
  std::vector<int> id(patches.size());for(size_t i=0;i<id.size();i++)id[i]=i;
  std::sort(id.begin(),id.end(),[&](int a,int c){return patches[a].h>patches[c].h;});
  int x=0,y=0,row=0;for(int i:id){auto&p=patches[i];if(x+p.w+2>W){x=0;y+=row;row=0;}p.x=x+1;p.y=y+1;x+=p.w+2;row=std::max(row,p.h+2);}
  int H=y+row;std::vector<uint8_t> img(size_t(W)*H*3);
  for(auto&p:patches){
   for(int j=-1;j<=p.h;j++)for(int i=-1;i<=p.w;i++){P c=p.col(std::clamp((i+.5f)/p.w,0.f,1.f),std::clamp((j+.5f)/p.h,0.f,1.f));
    auto*q=&img[(size_t(p.y+j)*W+p.x+i)*3];q[0]=b(c.x);q[1]=b(c.y);q[2]=b(c.z);}
   uint32_t k=v.size();int n=8; // 8x8 cells: enough for vertex effects
   for(int j=0;j<=n;j++)for(int i=0;i<=n;i++){float a=float(i)/n,d=float(j)/n;P c=p.col(a,d);
    v.push_back({p.o.x+p.dx.x*a+p.dy.x*d,p.o.y+p.dx.y*a+p.dy.y*d,p.o.z+p.dx.z*a+p.dy.z*d,(p.x+a*p.w)/W,1-(p.y+d*p.h)/H,{b(c.x),b(c.y),b(c.z),uint8_t(p.mat)}});
    if(i&&j){uint32_t s=k+j*(n+1)+i;for(uint32_t q:{s-n-2,s-n-1,s,s-n-2,s,s-1})t.push_back(q);}}
  }
  FILE*f=fopen((name+".ppm").c_str(),"wb");fprintf(f,"P6 %d %d 255\n",W,H);fwrite(img.data(),1,img.size(),f);fclose(f);
  printf("%s atlas %dx%d, %zu patches\n",name.c_str(),W,H,patches.size());
 }
 void save(std::string name){uint32_t h[]={uint32_t(v.size()),uint32_t(t.size()/3),uint32_t(l.size()/6)};
  FILE*f=fopen((name+".bin").c_str(),"wb");fwrite(h,4,3,f);fwrite(v.data(),24,v.size(),f);fwrite(t.data(),4,t.size(),f);fwrite(l.data(),4,l.size(),f);if(fclose(f))exit(3);}
};
static_assert(sizeof(Vtx)==24);
// camera line: frame eye right up forward focal cx cy k1 k2 (1600x900 picture)
template<class V>void camera(FILE*f,int n,V o,V r,V u,V d,double fo,double cx,double cy,double k1,double k2){
 fprintf(f,"%d %.7f %.7f %.7f %.7f %.7f %.7f %.7f %.7f %.7f %.7f %.7f %.7f %.6f %.6f %.6f %.8f %.8f\n",n,o.x,o.y,o.z,r.x,r.y,r.z,u.x,u.y,u.z,d.x,d.y,d.z,fo,cx,cy,k1,k2);}
}
